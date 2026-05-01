# StreamGrab

基于 [yt-dlp](https://github.com/yt-dlp/yt-dlp) 的 Web 视频下载工具。

## 功能

- 支持 YouTube、Bilibili 等主流视频平台
- 自动解析视频信息（标题、封面、时长、可用格式）
- 视频 + 音频自动合并（需 ffmpeg）
- Cloudflare 保护站点自动使用浏览器指纹伪装
- 可选择上传 cookies 登录账号下载受限内容

## 安装

```bash
pip install -r requirements.txt
```

系统依赖：

| 依赖 | 用途 |
|------|------|
| ffmpeg | 音视频合并 |
| deno (可选) | YouTube JS 运行时 |

macOS 安装 ffmpeg：

```bash
brew install ffmpeg
# 或
conda install -c conda-forge ffmpeg
```

## 启动

```bash
python app.py
```

浏览器打开 `http://localhost:8080`。

## Cookies（可选）

YouTube 部分视频需要登录。用浏览器扩展导出 cookies.txt，在界面上传即可。

- Chrome: [Get cookies.txt LOCALLY](https://chromewebstore.google.com/detail/get-cookiestxt-locally/cclelndahbckbenkjhflpdbgdldlbecc)
- Firefox: [cookies.txt](https://addons.mozilla.org/en-US/firefox/addon/cookies-txt/)

## 技术栈

- Backend: Flask + yt-dlp
- Frontend: Vanilla HTML/CSS/JS
- Cloudflare 绕过: curl_cffi

## License

MIT
