package com.novaai.companion.ui.theme

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

val NovaCharcoal = Color(0xFF0F1012)
val NovaSurface = Color(0xFF181A1E)
val NovaGold = Color(0xFFD4AF6A)
val NovaGoldSoft = Color(0xFFE6C98E)
val NovaTextPrimary = Color(0xFFF2EFE9)
val NovaTextSecondary = Color(0xFFA4A9B3)

private val DarkColors = darkColorScheme(
    primary = NovaGold,
    onPrimary = NovaCharcoal,
    background = NovaCharcoal,
    surface = NovaSurface,
    onBackground = NovaTextPrimary,
    onSurface = NovaTextPrimary,
    secondary = NovaGoldSoft
)

private val LightColors = lightColorScheme(
    primary = Color(0xFF8C6B2F),
    onPrimary = Color.White,
    background = Color(0xFFF7F5F0),
    surface = Color.White,
    onBackground = Color(0xFF16171A),
    onSurface = Color(0xFF16171A)
)

@Composable
fun NovaTheme(darkTheme: Boolean = isSystemInDarkTheme(), content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = if (darkTheme) DarkColors else LightColors,
        content = content
    )
}
