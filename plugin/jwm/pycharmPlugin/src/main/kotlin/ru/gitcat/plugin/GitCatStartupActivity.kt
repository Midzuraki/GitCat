package ru.gitcat.plugin

import com.intellij.openapi.project.Project
import com.intellij.openapi.startup.ProjectActivity
import com.intellij.openapi.wm.WindowManager
import java.awt.event.WindowAdapter
import java.awt.event.WindowEvent

class GitCatStartupActivity : ProjectActivity {
    override suspend fun execute(project: Project) {
        val basePath = project.basePath ?: return

        // Отправляем путь сразу при открытии проекта
        GitCatClient.sendIdeProject(basePath)

        // Отправляем заново, если окно проекта снова получило фокус
        val frame = WindowManager.getInstance().getFrame(project)
        frame?.addWindowFocusListener(object : WindowAdapter() {
            override fun windowGainedFocus(e: WindowEvent?) {
                GitCatClient.sendIdeProject(basePath)
            }
        })
    }
}
