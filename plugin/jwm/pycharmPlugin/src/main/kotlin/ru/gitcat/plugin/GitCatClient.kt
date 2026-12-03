package ru.gitcat.plugin

import java.net.URI
import java.net.http.HttpClient
import java.net.http.HttpRequest
import java.net.http.HttpResponse
import java.nio.charset.StandardCharsets
import java.nio.file.Files
import java.nio.file.Path
import java.time.Duration

object GitCatClient {
    private val http: HttpClient = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build()

    fun infoFilePath(): Path {
        val override = System.getenv("GITCAT_HOME")
        if (!override.isNullOrBlank()) {
            return Path.of(override, "server.info")
        }
        val os = System.getProperty("os.name").lowercase()
        val baseDir = if (os.contains("win")) {
            val localAppData = System.getenv("LOCALAPPDATA")
                ?: Path.of(System.getProperty("user.home"), "AppData", "Local").toString()
            Path.of(localAppData, "gitcat")
        } else {
            val xdg = System.getenv("XDG_DATA_HOME")
                ?: Path.of(System.getProperty("user.home"), ".local", "share").toString()
            Path.of(xdg, "gitcat")
        }
        return baseDir.resolve("server.info")
    }

    private fun readServerInfo(): Pair<String, String>? {
        val path = infoFilePath()
        if (!Files.exists(path)) return null
        return try {
            val parts = Files.readString(path, StandardCharsets.UTF_8).trim().split(Regex("\\s+"))
            if (parts.size >= 2) parts[0] to parts[1] else null
        } catch (_: Exception) {
            null
        }
    }

    /** Отправляет путь текущего проекта в PyCharm на POST /ide */
    fun sendIdeProject(projectPath: String, onDone: ((Boolean) -> Unit)? = null) {
        val (port, token) = readServerInfo() ?: run {
            onDone?.invoke(false)
            return
        }
        val request = HttpRequest.newBuilder()
            .uri(URI.create("http://127.0.0.1:$port/ide"))
            .header("X-Gitcat-Token", token)
            .POST(HttpRequest.BodyPublishers.ofString(projectPath, StandardCharsets.UTF_8))
            .build()

        http.sendAsync(request, HttpResponse.BodyHandlers.ofString())
            .thenAccept { resp -> onDone?.invoke(resp.statusCode() == 200) }
            .exceptionally {
                onDone?.invoke(false)
                null
            }
    }

    /** Запрашивает текущий активный репозиторий и источник с GET /active */
    fun fetchActive(onResult: (String?) -> Unit) {
        val (port, token) = readServerInfo() ?: run {
            onResult(null)
            return
        }
        val request = HttpRequest.newBuilder()
            .uri(URI.create("http://127.0.0.1:$port/active"))
            .header("X-Gitcat-Token", token)
            .GET()
            .build()

        http.sendAsync(request, HttpResponse.BodyHandlers.ofString())
            .thenAccept { resp ->
                if (resp.statusCode() == 200) onResult(resp.body()) else onResult(null)
            }
            .exceptionally {
                onResult(null)
                null
            }
    }
}
