document.addEventListener('DOMContentLoaded', () => {
    // --- Elements ---
    const urlInput = document.getElementById('urlInput');
    const searchBtn = document.getElementById('searchBtn');
    const pasteBtn = document.getElementById('pasteBtn');
    const errorMsg = document.getElementById('errorMsg');
    
    const loadingSection = document.getElementById('loadingSection');
    const resultSection = document.getElementById('resultSection');
    
    // Result Elements
    const videoThumb = document.getElementById('videoThumb');
    const videoTitle = document.getElementById('videoTitle');
    const videoSource = document.getElementById('videoSource');
    const durationText = document.getElementById('durationText');
    const formatSelect = document.getElementById('formatSelect');
    const downloadBtn = document.getElementById('downloadBtn');

    // --- Event Listeners ---
    
    // 1. Tombol Paste (Khusus Desktop/Browser yang support)
    pasteBtn.addEventListener('click', async () => {
        try {
            const text = await navigator.clipboard.readText();
            urlInput.value = text;
            urlInput.focus();
        } catch (err) {
            console.error('Failed to read clipboard', err);
        }
    });

    // 2. Tombol Enter di Input
    urlInput.addEventListener('keypress', (e) => {
        if (e.key === 'Enter') {
            handleSearch();
        }
    });

    // 3. Tombol Search/Proses
    searchBtn.addEventListener('click', handleSearch);

    // 4. Tombol Download Akhir
    downloadBtn.addEventListener('click', () => {
        const url = urlInput.value;
        const formatId = formatSelect.value;
        
        if (!formatId) return;

        // Redirect browser ke endpoint streaming
        // Ini akan memicu download dialog bawaan browser
        const downloadUrl = `/api/stream?url=${encodeURIComponent(url)}&format_id=${formatId}`;
        window.location.href = downloadUrl;
    });

    // --- Functions ---

    async function handleSearch() {
        const url = urlInput.value.trim();
        
        // Reset UI
        errorMsg.classList.add('hidden');
        resultSection.classList.add('hidden');
        
        if (!url) {
            showError("Mohon masukkan tautan video.");
            return;
        }

        // Tampilkan Loading
        loadingSection.classList.remove('hidden');
        searchBtn.disabled = true;
        searchBtn.classList.add('opacity-50', 'cursor-not-allowed');

        try {
            // Panggil API Backend
            const response = await fetch('/api/get-info', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ url: url })
            });

            const data = await response.json();

            if (!response.ok) {
                throw new Error(data.error || 'Gagal mengambil data video.');
            }

            // Sukses: Tampilkan Hasil
            renderResult(data);

        } catch (err) {
            showError(err.message);
        } finally {
            // Sembunyikan Loading
            loadingSection.classList.add('hidden');
            searchBtn.disabled = false;
            searchBtn.classList.remove('opacity-50', 'cursor-not-allowed');
        }
    }

    function renderResult(data) {
        // Isi data ke elemen HTML
        videoTitle.textContent = data.title;
        videoThumb.src = data.thumbnail;
        videoSource.textContent = data.source;
        durationText.textContent = data.duration || "N/A";

        // Reset dan isi opsi format
        formatSelect.innerHTML = '';
        
        if (data.formats.length === 0) {
             const option = document.createElement('option');
             option.text = "Tidak ada format yang tersedia";
             formatSelect.add(option);
             downloadBtn.disabled = true;
        } else {
            downloadBtn.disabled = false;
            data.formats.forEach(format => {
                const option = document.createElement('option');
                option.value = format.format_id;
                
                // Format teks opsi: "1080p (mp4) - 25MB"
                const size = format.filesize ? ` - ${formatFileSize(format.filesize)}` : '';
                option.text = `${format.resolution} (${format.ext})${size}`;
                
                formatSelect.add(option);
            });
        }

        // Munculkan Card Hasil
        resultSection.classList.remove('hidden');
    }

    function showError(msg) {
        errorMsg.textContent = msg;
        errorMsg.classList.remove('hidden');
    }

    // Helper: Konversi byte ke MB
    function formatFileSize(bytes) {
        if (bytes === 0) return '0 B';
        const k = 1024;
        const sizes = ['B', 'KB', 'MB', 'GB'];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        return parseFloat((bytes / Math.pow(k, i)).toFixed(1)) + ' ' + sizes[i];
    }
});