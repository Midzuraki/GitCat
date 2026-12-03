package ru.gitcat.plugin

import com.intellij.openapi.application.ApplicationManager
import com.intellij.openapi.project.Project
import com.intellij.openapi.wm.ToolWindow
import com.intellij.openapi.wm.ToolWindowFactory
import com.intellij.ui.components.JBLabel
import com.intellij.ui.components.JBPanel
import com.intellij.ui.content.ContentFactory
import com.intellij.util.ui.JBUI
import java.awt.BorderLayout
import java.awt.FlowLayout
import javax.swing.JButton

class GitCatToolWindow : ToolWindowFactory {
    override fun createToolWindowContent(project: Project, toolWindow: ToolWindow) {
        val rootPanel = JBPanel<JBPanel<*>>(BorderLayout()).apply {
            border = JBUI.Borders.empty(12)
        }

        val statusLabel = JBLabel("Проверяю связь с агентом GitCat...")
        val refreshButton = JButton("Обновить статус")

        fun updateStatus() {
            val basePath = project.basePath
            if (basePath != null) {
                GitCatClient.sendIdeProject(basePath)
            }
            GitCatClient.fetchActive { json ->
                ApplicationManager.getApplication().invokeLater {
                    statusLabel.text = if (json != null) {
                        "<html>" +
                                "<h3>GitCat на связи</h3>" +
                                "<p><b>Проект IDE:</b> ${basePath ?: "не открыт"}</p>" +
                                "<p><b>Ответ агента:</b> <code>$json</code></p>" +
                                "</html>"
                    } else {
                        "<html>" +
                                "<h3>Агент GitCat не запущен</h3>" +
                                "<p>Запустите <b>GitCat.exe</b> (или <code>gitcat serve</code>), " +
                                "чтобы котик начал следить за репозиторием.</p>" +
                                "<p><small>Ожидаемый файл: ${GitCatClient.infoFilePath()}</small></p>" +
                                "</html>"
                    }
                }
            }
        }

        refreshButton.addActionListener { updateStatus() }

        val topControls = JBPanel<JBPanel<*>>(FlowLayout(FlowLayout.LEFT, 0, 8)).apply {
            add(refreshButton)
        }

        rootPanel.add(statusLabel, BorderLayout.NORTH)
        rootPanel.add(topControls, BorderLayout.CENTER)

        val content = ContentFactory.getInstance().createContent(rootPanel, "", false)
        toolWindow.contentManager.addContent(content)

        updateStatus()
    }
}