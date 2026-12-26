import path from 'node:path';
import { app, BrowserWindow, ipcMain, screen, session } from 'electron';
import { registerIpcHandlers } from './ipc';

let mainWindow: BrowserWindow | null = null;
let miniBotWindow: BrowserWindow | null = null;

const DEV_SERVER_URL = process.env.NOVA_DEV_URL;

function isAllowedNavigation(targetUrl: string): boolean {
  if (targetUrl.startsWith('file://')) return true;
  if (DEV_SERVER_URL && targetUrl.startsWith(DEV_SERVER_URL)) return true;
  return false;
}

function createMiniBotWindow(): void {
  if (miniBotWindow && !miniBotWindow.isDestroyed()) return;

  const { workArea } = screen.getPrimaryDisplay();
  const width = 132;
  const height = 140;

  miniBotWindow = new BrowserWindow({
    width,
    height,
    x: workArea.x + workArea.width - width - 18,
    y: workArea.y + workArea.height - height - 18,
    frame: false,
    transparent: true,
    alwaysOnTop: true,
    resizable: false,
    skipTaskbar: true,
    hasShadow: false,
    show: false,
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
      webSecurity: true,
      allowRunningInsecureContent: false,
      devTools: false,
    },
  });

  miniBotWindow.webContents.setWindowOpenHandler(() => ({ action: 'deny' }));
  // Note: mini-bot.html lives in ../electron/mini-bot.html relative to dist-electron/
  const botPath = path.join(__dirname, '..', 'electron', 'mini-bot.html');
  void miniBotWindow.loadFile(botPath);

  miniBotWindow.on('closed', () => {
    miniBotWindow = null;
  });
}

function showMiniBot(): void {
  if (!miniBotWindow || miniBotWindow.isDestroyed()) {
    createMiniBotWindow();
  }
  miniBotWindow?.showInactive();
}

function hideMiniBot(): void {
  if (miniBotWindow && !miniBotWindow.isDestroyed()) {
    miniBotWindow.hide();
  }
}

function restoreMainWindow(): void {
  hideMiniBot();
  if (mainWindow && !mainWindow.isDestroyed()) {
    if (mainWindow.isMinimized()) mainWindow.restore();
    mainWindow.show();
    mainWindow.focus();
  }
}

function createMainWindow(): void {
  mainWindow = new BrowserWindow({
    width: 1180,
    height: 760,
    minWidth: 900,
    minHeight: 620,
    backgroundColor: '#0a0a0a',
    title: 'NOVA AI',
    autoHideMenuBar: true,
    show: false,
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
      webSecurity: true,
      allowRunningInsecureContent: false,
      devTools: !app.isPackaged,
    },
  });

  mainWindow.once('ready-to-show', () => {
    mainWindow?.show();
  });

  mainWindow.on('minimize', () => {
    showMiniBot();
  });

  mainWindow.on('restore', () => {
    hideMiniBot();
  });

  mainWindow.webContents.setWindowOpenHandler(() => ({ action: 'deny' }));
  mainWindow.webContents.on('will-navigate', (event, url) => {
    if (!isAllowedNavigation(url)) {
      event.preventDefault();
    }
  });

  if (DEV_SERVER_URL) {
    void mainWindow.loadURL(DEV_SERVER_URL);
  } else {
    const indexPath = path.join(__dirname, '..', 'dist-renderer', 'index.html');
    void mainWindow.loadFile(indexPath);
  }

  mainWindow.on('closed', () => {
    mainWindow = null;
    if (miniBotWindow && !miniBotWindow.isDestroyed()) {
      miniBotWindow.close();
    }
  });
}

const gotSingleInstanceLock = app.requestSingleInstanceLock();
if (!gotSingleInstanceLock) {
  app.quit();
} else {
  app.on('second-instance', () => {
    restoreMainWindow();
  });
}

app.whenReady().then(() => {
  session.defaultSession.setPermissionRequestHandler((webContents, permission, callback, details) => {
    const url = webContents.getURL();
    const isTrustedLocal =
      url.startsWith('file://') ||
      (DEV_SERVER_URL ? url.startsWith(DEV_SERVER_URL) : false);
    const isAudioOnly =
      permission === 'media' &&
      (!details ||
        !('mediaTypes' in details) ||
        !details.mediaTypes ||
        details.mediaTypes.every((t) => t === 'audio'));

    callback(Boolean(isTrustedLocal && isAudioOnly));
  });

  registerIpcHandlers();

  ipcMain.handle('nova:restore-main', () => {
    restoreMainWindow();
    return { restored: true };
  });

  ipcMain.handle('nova:enter-mini', () => {
    if (mainWindow && !mainWindow.isDestroyed()) {
      mainWindow.minimize();
    }
    showMiniBot();
    return { mini: true };
  });

  createMainWindow();
  createMiniBotWindow();

  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) {
      createMainWindow();
    }
  });
});

app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') {
    app.quit();
  }
});
