import time
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_v1_router, root_router
from app.brain.context_engine import ContextEngine
from app.brain.file_assistant import FileAssistant
from app.brain.intent import IntentAnalyzer
from app.brain.llm_provider import create_llm_provider
from app.brain.planner import TaskPlanner
from app.brain.research_assistant import ResearchAssistant
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging
from app.database.mongo import MongoManager
from app.database.task_repository import TaskRepository
from app.memory.memory_manager import MemoryManager
from app.memory.memory_retriever import MemoryRetriever
from app.memory.memory_summarizer import MemorySummarizer
from app.orchestrator.executor import PlanExecutor
from app.orchestrator.task_manager import TaskManager
from app.orchestrator.tool_registry import build_default_tool_registry
from app.orchestrator.verification import ResultVerifier
from app.orchestrator.workflow_engine import WorkflowEngine
from app.security.audit_logger import AuditLogger
from app.security.device_auth import DeviceAuthManager
from app.security.permissions import PermissionPolicy
from app.tools.browser.browser_manager import BrowserSessionManager
from app.tools.browser.page_reader import PageReader
from app.tools.browser.search_engine import WebSearchService
from app.tools.files.document_reader import DocumentReader
from app.tools.files.folder_manager import FolderManager
from app.voice.speech_to_text import SpeechToTextService
from app.voice.text_to_speech import TextToSpeechService


def create_app() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    settings = get_settings()
    logger = configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
        logger.info("Starting %s v%s (%s)", settings.app_name, settings.app_version, settings.environment)
        app.state.started_at = time.monotonic()
        app.state.mongo.connect()
        app.state.task_repository.ensure_indexes()
        app.state.memory_manager.ensure_indexes()
        app.state.workflow_engine.ensure_indexes()
        app.state.device_auth.ensure_indexes()
        # Preload Whisper model asynchronously so first voice command has zero cold-start delay
        if settings.environment != "test":
            app.state.stt_service.preload_in_background()
        try:
            yield
        finally:
            app.state.tts_service.stop()
            app.state.browser_manager.close()
            app.state.executor.shutdown()
            app.state.mongo.close()
            logger.info("Shutdown complete for %s", settings.app_name)

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="Local FastAPI backend foundation for NOVA AI personal desktop assistant.",
        lifespan=lifespan,
    )

    mongo = MongoManager(settings)
    task_repository = TaskRepository(mongo)
    llm_provider = create_llm_provider(settings)

    browser_manager = BrowserSessionManager()
    search_service = WebSearchService(browser_manager)
    page_reader = PageReader(browser_manager)
    research_assistant = ResearchAssistant(
        llm_provider=llm_provider,
        browser_manager=browser_manager,
        search_service=search_service,
        page_reader=page_reader,
    )
    folder_manager = FolderManager()
    document_reader = DocumentReader(folder_manager)
    file_assistant = FileAssistant(llm_provider=llm_provider, reader=document_reader)

    tool_registry = build_default_tool_registry(
        mongo,
        browser_manager=browser_manager,
        research_assistant=research_assistant,
        file_assistant=file_assistant,
    )
    audit_logger = AuditLogger(mongo)
    policy = PermissionPolicy(audit_logger=audit_logger)
    verifier = ResultVerifier()
    executor = PlanExecutor(registry=tool_registry, verifier=verifier, policy=policy)
    intent_analyzer = IntentAnalyzer(llm_provider)
    planner = TaskPlanner(
        llm_provider=llm_provider,
        tool_registry=tool_registry,
        max_steps=settings.llm_max_steps,
    )

    memory_manager = MemoryManager(mongo)
    memory_retriever = MemoryRetriever(memory_manager, task_repository)
    memory_summarizer = MemorySummarizer()
    context_engine = ContextEngine(memory_manager, memory_retriever, memory_summarizer)

    task_manager = TaskManager(
        intent_analyzer=intent_analyzer,
        planner=planner,
        tool_registry=tool_registry,
        policy=policy,
        executor=executor,
        repository=task_repository,
        context_engine=context_engine,
    )
    workflow_engine = WorkflowEngine(
        mongo=mongo,
        registry=tool_registry,
        policy=policy,
        verifier=verifier,
    )
    stt_service = SpeechToTextService(
        model_size=settings.whisper_model_size,
        device=settings.whisper_device,
        compute_type=settings.whisper_compute_type,
    )
    tts_service = TextToSpeechService(
        rate=settings.tts_rate,
        volume=settings.tts_volume,
    )

    app.state.settings = settings
    app.state.started_at = time.monotonic()
    app.state.mongo = mongo
    app.state.browser_manager = browser_manager
    app.state.executor = executor
    app.state.task_repository = task_repository
    app.state.tool_registry = tool_registry
    app.state.task_manager = task_manager
    app.state.workflow_engine = workflow_engine
    app.state.memory_manager = memory_manager
    app.state.memory_retriever = memory_retriever
    app.state.audit_logger = audit_logger
    app.state.device_auth = DeviceAuthManager(mongo)
    app.state.intent_llm = llm_provider
    app.state.stt_service = stt_service
    app.state.tts_service = tts_service

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Accept"],
    )

    register_exception_handlers(app)
    app.include_router(root_router)
    app.include_router(api_v1_router)

    return app


app = create_app()
