import os
import requests
from flask import Flask, render_template, request, jsonify, Response, stream_with_context
import yt_dlp

app = Flask(__name__)

# --- UPDATE KONFIGURASI ---
YDL_OPTIONS = {
    'format': 'best',
    'noplaylist': True,
    'quiet': True,
    'no_warnings': True,
    'geo_bypass': True,
    
    # TAMBAHAN KHUSUS UNTUK INSTAGRAM:
    # Menyamar sebagai iPhone agar Instagram mengira ini user asli
    'http_headers': {
        'User-Agent': 'Mozilla/5.0 (iPhone; CPU iPhone OS 14_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 Instagram 123.0.0.21.115',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
        'Accept-Language': 'en-us',
        'Sec-Fetch-Mode': 'navigate',
    }
}

@app.route('/')
def index():
    """Merender halaman depan (Frontend)."""
    return render_template('index.html')

@app.route('/api/get-info', methods=['POST'])
def get_info():
    """
    Langkah 1: Mengambil Metadata Video & Audio.
    """
    url = request.json.get('url')
    
    if not url:
        return jsonify({'error': 'URL tidak boleh kosong'}), 400

    try:
        with yt_dlp.YoutubeDL(YDL_OPTIONS) as ydl:
            info = ydl.extract_info(url, download=False)
            
            video_data = {
                'title': info.get('title'),
                'thumbnail': info.get('thumbnail'),
                'duration': info.get('duration_string'),
                'source': info.get('extractor_key'),
                'formats': []
            }

            seen_resolutions = set()

            # --- LOGIKA FILTER VIDEO & AUDIO ---
            for f in info['formats']:
                
                vcodec = f.get('vcodec')
                acodec = f.get('acodec')
                ext = f.get('ext')
                filesize = f.get('filesize_approx') or f.get('filesize') or 0

                # 1. AMBIL VIDEO (Harus ada Gambar DAN Suara)
                # Kita terima mp4 dan webm agar opsi resolusi lebih banyak
                if vcodec != 'none' and acodec != 'none' and ext in ['mp4', 'webm']:
                    resolution = f.get('resolution') or f'{f.get("width")}x{f.get("height")}'
                    
                    if resolution not in seen_resolutions:
                        video_data['formats'].append({
                            'format_id': f['format_id'],
                            'resolution': resolution,
                            'ext': ext,
                            'filesize': filesize,
                            'type': 'video' # Penanda tipe
                        })
                        seen_resolutions.add(resolution)

                # 2. AMBIL AUDIO ONLY (Untuk fitur MP3/M4A)
                # vcodec='none' artinya tidak ada gambar (hemat kuota download user)
                # Kita prioritaskan 'm4a' karena paling kompatibel dibanding webm audio
                elif vcodec == 'none' and acodec != 'none' and ext == 'm4a':
                    # Cek agar tidak duplikat audio (biasanya yt punya beberapa bitrate)
                    # Kita ambil satu saja yang ukurannya masuk akal (>0)
                    if 'audio_m4a' not in seen_resolutions:
                        video_data['formats'].append({
                            'format_id': f['format_id'],
                            'resolution': 'Audio Only',
                            'ext': 'm4a', # Youtube stream biasanya m4a (AAC), bukan native mp3
                            'filesize': filesize,
                            'type': 'audio'
                        })
                        seen_resolutions.add('audio_m4a')

            # Urutkan: Video resolusi tinggi di atas, Audio di paling bawah
            video_data['formats'].sort(key=lambda x: (x['type'] == 'audio', x['filesize']), reverse=True)
            
            return jsonify(video_data)

    except Exception as e:
        print(f"Error: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/stream')
def stream_video():
    """
    Langkah 2: Proses Download (Direct Stream).
    """
    video_url_input = request.args.get('url')
    format_id = request.args.get('format_id')

    if not video_url_input or not format_id:
        return "Parameter kurang", 400

    try:
        ydl_opts = {'quiet': True}
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(video_url_input, download=False)
            
            # Cari format yang dipilih user
            selected_format = None

            # --- SISIPKAN INI UNTUK CEK DI TERMINAL ---
            print(f"Total format ditemukan: {len(info['formats'])}")
            for debug_f in info['formats']:
                print(f"ID: {debug_f['format_id']} | Ext: {debug_f.get('ext')} | Res: {debug_f.get('resolution')} | Vcodec: {debug_f.get('vcodec')} | Acodec: {debug_f.get('acodec')}")
            # ------------------------------------------

            for f in info['formats']:
                if f['format_id'] == format_id:
                    selected_format = f
                    break
            
            if not selected_format:
                return "Format tidak ditemukan", 404

            direct_url = selected_format['url']
            # Ambil ekstensi asli dari format yang dipilih (mp4/webm/m4a)
            file_ext = selected_format['ext'] 
            
            # Request ke server Youtube
            req_proxy = requests.get(direct_url, stream=True)

            # Header agar nama file dan ekstensi benar saat didownload
            # sanitize_filename digunakan agar nama file aman
            safe_title = "".join([c for c in info["title"] if c.isalpha() or c.isdigit() or c==' ']).strip()
            filename = f"{safe_title}.{file_ext}"

            headers = {
                'Content-Disposition': f'attachment; filename="{filename}"',
                'Content-Type': req_proxy.headers.get('Content-Type'), # Gunakan content-type asli dari Youtube
            }

            return Response(
                stream_with_context(req_proxy.iter_content(chunk_size=4096)), # Chunk size diperbesar sedikit
                headers=headers
            )

    except Exception as e:
        return f"Terjadi kesalahan: {str(e)}", 500

if __name__ == '__main__':
    app.run(debug=True, port=5000)