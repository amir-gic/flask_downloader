from flask import Flask, request, Response, stream_with_context
import requests
from urllib.parse import urlparse, unquote
import mimetypes
import logging

app = Flask(__name__)

# فعال کردن لاگ برای خطایابی
logging.basicConfig(level=logging.DEBUG)

@app.route('/proxy', methods=['GET', 'POST'])
def proxy():
    try:
        # دریافت و دیکود کردن URL
        encoded_url = request.args.get('url')
        if not encoded_url:
            return "❌ لطفاً پارامتر 'url' را وارد کنید", 400
        
        # دیکود کردن URL (تبدیل %3F به ? و غیره)
        target_url = unquote(encoded_url)
        
        # بررسی اعتبار URL
        if not target_url.startswith(('http://', 'https://')):
            target_url = 'https://' + target_url
        
        app.logger.info(f"Proxying request to: {target_url}")
        
        # آماده‌سازی هدرها
        headers = {}
        for key, value in request.headers:
            if key.lower() not in ['host', 'connection', 'content-length']:
                headers[key] = value
        
        # اضافه کردن User-Agent اگر نبود
        if 'user-agent' not in headers:
            headers['User-Agent'] = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        
        # ارسال درخواست
        resp = requests.request(
            method=request.method,
            url=target_url,
            headers=headers,
            params=request.args,
            data=request.get_data(),
            cookies=request.cookies,
            stream=True,
            allow_redirects=True,
            timeout=30  # تایم‌اوت 30 ثانیه
        )
        
        # تشخیص دانلود
        is_download = False
        
        # پارامتر دانلود اجباری
        if request.args.get('download') == '1':
            is_download = True
        
        # هدر Content-Disposition
        content_disposition = resp.headers.get('content-disposition', '')
        if 'attachment' in content_disposition:
            is_download = True
        
        # پسوند فایل
        parsed_url = urlparse(target_url)
        path = parsed_url.path
        if '.' in path:
            file_ext = path.split('.')[-1].lower()
            download_extensions = ['zip', 'rar', '7z', 'pdf', 'mp4', 'mp3', 'exe', 
                                  'deb', 'rpm', 'iso', 'torrent', 'doc', 'docx', 
                                  'jpg', 'jpeg', 'png', 'gif', 'webm', 'mkv', 'apk']
            if file_ext in download_extensions:
                is_download = True
        
        # حذف هدرهای مشکل‌ساز
        excluded_headers = ['content-encoding', 'transfer-encoding', 'connection', 
                           'content-length', 'keep-alive']
        response_headers = []
        
        for name, value in resp.raw.headers.items():
            if name.lower() not in excluded_headers:
                response_headers.append((name, value))
        
        # اضافه کردن هدر دانلود
        if is_download:
            filename = path.split('/')[-1] if '/' in path else 'download'
            if not '.' in filename:
                content_type = resp.headers.get('content-type', '')
                ext = mimetypes.guess_extension(content_type) or '.bin'
                filename += ext
            
            response_headers.append(('Content-Disposition', f'attachment; filename="{filename}"'))
            app.logger.info(f"Download mode: {filename}")
        
        # ایجاد پاسخ با استریم
        response = Response(
            stream_with_context(resp.iter_content(chunk_size=8192)),
            status=resp.status_code,
            headers=dict(response_headers)
        )
        
        return response
        
    except requests.exceptions.Timeout:
        app.logger.error("Request timeout")
        return "❌ زمان اتصال به سرور تمام شد", 504
    except requests.exceptions.ConnectionError:
        app.logger.error("Connection error")
        return "❌ خطا در اتصال به سرور مقصد", 502
    except Exception as e:
        app.logger.error(f"Unexpected error: {str(e)}")
        return f"❌ خطای داخلی: {str(e)}", 500

@app.route('/')
def home():
    return """
    <!DOCTYPE html>
    <html>
    <head>
        <title>Web Proxy پایدار</title>
        <style>
            body { font-family: Arial; max-width: 800px; margin: 50px auto; padding: 20px; }
            input, button { padding: 10px; margin: 5px; font-size: 16px; }
            input { width: 60%; }
            button { background: #4CAF50; color: white; border: none; cursor: pointer; }
            button:hover { background: #45a049; }
            .error { color: red; background: #ffeeee; padding: 10px; margin: 10px 0; }
            .success { color: green; background: #eeffee; padding: 10px; margin: 10px 0; }
            .example { background: #f0f0f0; padding: 10px; margin-top: 20px; border-radius: 5px; }
        </style>
    </head>
    <body>
        <h1>🚀 پروکسی شخصی پایدار</h1>
        
        <div id="status"></div>
        
        <div>
            <h3>وارد آدرس شوید:</h3>
            <input type="text" id="url" placeholder="https://example.com/file.zip" style="width: 70%;">
            <button onclick="testProxy(false)">باز کردن</button>
            <button onclick="testProxy(true)" style="background: #2196F3;">دانلود</button>
        </div>
        
        <div class="example">
            <h3>تست با لینک شما (که خطا داد):</h3>
            <button onclick="fixGoogleImage()">🔧 تست لینک گوگل (اصلاح شده)</button>
            <button onclick="testSimple()">📸 تست تصویر ساده</button>
        </div>
        
        <div class="example">
            <h3>لینک‌های تست:</h3>
            <button onclick="testUrl('https://httpbin.org/image/jpeg')">🖼️ تصویر JPG</button>
            <button onclick="testUrl('https://speedtest.tele2.net/1MB.zip')">📦 فایل ZIP 1MB</button>
            <button onclick="testUrl('https://www.w3.org/WAI/ER/tests/xhtml/testfiles/resources/pdf/dummy.pdf')">📄 PDF</button>
        </div>
        
        <div class="example">
            <h3>لینک مستقیم فعلی:</h3>
            <code id="currentLink"></code>
        </div>
        
        <script>
            function testProxy(download) {
                const url = document.getElementById('url').value;
                if (!url) {
                    showStatus('لطفاً آدرس را وارد کنید', 'error');
                    return;
                }
                
                let proxyUrl = `/proxy?url=${encodeURIComponent(url)}`;
                if (download) {
                    proxyUrl += '&download=1';
                }
                
                window.open(proxyUrl, '_blank');
                showStatus('در حال باز کردن...', 'success');
            }
            
            function testUrl(url) {
                document.getElementById('url').value = url;
                testProxy(false);
            }
            
            function fixGoogleImage() {
                // لینکی که شما امتحان کردید (اصلاح شده)
                const url = 'https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcQHUOdijiUeHLGd422FraI_zeTHKrjxjCYzZw&s';
                document.getElementById('url').value = url;
                testProxy(true);
            }
            
            function testSimple() {
                const url = 'https://picsum.photos/200/300';
                document.getElementById('url').value = url;
                testProxy(false);
            }
            
            function showStatus(msg, type) {
                const statusDiv = document.getElementById('status');
                statusDiv.innerHTML = `<div class="${type}">${msg}</div>`;
                setTimeout(() => {
                    statusDiv.innerHTML = '';
                }, 3000);
            }
            
            // نمایش لینک فعلی
            const currentUrl = window.location.origin;
            document.getElementById('currentLink').innerHTML = 
                `${currentUrl}/proxy?url=https://example.com/image.jpg` + "<br>" +
                `${currentUrl}/proxy?url=https://example.com/file.zip&download=1`;
        </script>
    </body>
    </html>
    """

@app.errorhandler(500)
def internal_error(error):
    return "❌ خطای داخلی سرور. لطفاً بعداً تلاش کنید.", 500

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    
    app.run(debug=True, host='0.0.0.0', port=port)