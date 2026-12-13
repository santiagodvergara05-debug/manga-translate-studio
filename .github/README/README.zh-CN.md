# 🌌 Manga Translate Studio

**一款用于翻译和审校漫画、美漫及条漫的桌面工作区。**

[![许可证](https://img.shields.io/badge/许可证-Apache_2.0-blue.svg)](https://opensource.org/licenses/Apache-2.0)
[![界面语言](https://img.shields.io/badge/界面语言-10-7b61ff)](../../locales/index.json)
[![Windows](https://img.shields.io/badge/Windows-已支持-2ea44f)](#platform-availability)
[![macOS](https://img.shields.io/badge/macOS-即将推出-lightgrey)](#platform-availability)
[![Linux](https://img.shields.io/badge/Linux-即将推出-lightgrey)](#platform-availability)
[![姐妹项目](https://img.shields.io/badge/姐妹项目-Manga_Cleaner_Studio-ff007f)](https://github.com/NeTRuNNeRGLiTCH/manga-cleaner)

---

## 📖 关于

Manga Translate Studio 可帮助你翻译漫画页面、审校翻译结果，并生成适用于 [Manga Cleaner Studio](https://github.com/NeTRuNNeRGLiTCH/manga-cleaner) 的文本脚本。它还支持仅转录页面文本而不进行翻译，方便你根据项目需求选择合适的工作流程。

软件界面支持十种语言，你可以独立设置界面语言，不受翻译源语言和目标语言的限制。

### <a id="platform-availability"></a>平台支持

目前已提供 **Windows** 平台的打包应用程序，暂未提供 macOS 和 Linux 安装包。

---

## 🖥️ 工作区界面与流程

![MANGA TRANSLATE STUDIO 界面](../Ui.png)

> **图片说明：** 本截图中的漫画分镜仅用于展示应用程序界面和翻译工作流程，作品版权归原版权方所有。

---

## ✨ 核心功能

- **翻译或转录：** 支持对页面进行翻译，或仅提取画面中的可见文本而不翻译。
- **逐页审校：** 编辑翻译结果、对比备选译文，并实时跟踪每一页的处理状态。
- **批量处理：** 按顺序批量翻译页面，在其余页面继续处理的同时，即可提前审校已完成的页面。
- **自定义阅读设置：** 选择漫画媒介类型、源语言与目标语言，以及可选的文本阅读顺序设置。
- **自定义翻译指南：** 添加文风和术语规范，并指定需要由 AI 处理的文本类型和注释。
- **选择 AI 的思考方式：** 在支持时开启或关闭额外推理。推理程度由所选模型决定；部分模型要求必须开启。
- **查看 AI 摘要：** 所选模型提供推理摘要时，可以查看该摘要。
- **使用已保存的服务商配置：** 分别保存不同服务商的账号和所选模型。
- **查看使用记录：** 查看日期、服务商、配置档案、请求尝试次数，以及服务商提供的 Token 用量。
- **导出工作成果：** 导出为 Manga Cleaner 脚本、纯文本文件或 Word 文档。
- **流畅的画布操作：** 支持长图滚动浏览、使用 Ctrl 或 Alt + 鼠标滚轮缩放、按住空格键拖动画布，以及点击鼠标中键重置缩放。

可连接 **Google Gemini**、**Ollama**（本地或云端）或 **OpenRouter**。可用模型和功能取决于你的服务商账号及所选模型。

---

## 🤝 相关项目与致谢

Manga Translate Studio 是 [Manga Cleaner Studio](https://github.com/NeTRuNNeRGLiTCH/manga-cleaner) 的姐妹项目，两者共享设计语言与文件规范。

- **[NeTRuNNeRGLiTCH](https://github.com/NeTRuNNeRGLiTCH)：** Manga Cleaner Studio 及其基础工作室架构的创始人。
- **[MavikBow](https://github.com/MavikBow)：** Manga Cleaner Studio v3.2.0 中引入的多任务批量队列系统、深色主题稳定性优化及 UI 增强架构的原作者。
- **[santiagodvergara05-debug](https://github.com/santiagodvergara05-debug)：** Manga Cleaner Studio 核心贡献者，以及 Manga Translate Studio 的首席架构师。

---

## 📜 许可证

本项目基于 **Apache License 2.0** 开源许可分发。详情请参阅 [LICENSE](../../LICENSE)。
