/**
 * SynthWise AudioPlayer
 * Web Audio API 音频播放器组件
 */
class AudioPlayer {
    constructor(containerId) {
        this.container = document.getElementById(containerId);
        this.playBtn = document.getElementById('playBtn');
        this.progressContainer = document.getElementById('progressContainer');
        this.progressCurrent = document.getElementById('progressCurrent');
        this.currentTimeEl = document.getElementById('currentTime');
        this.totalTimeEl = document.getElementById('totalTime');
        this.downloadBtn = document.getElementById('downloadAudioBtn');
        this.fallbackEl = document.getElementById('audioFallback');
        this.downloadFallbackBtn = document.getElementById('downloadFallbackBtn');

        this.audioContext = null;
        this.audioBuffer = null;
        this.sourceNode = null;
        this.isPlaying = false;
        this.startTime = 0;
        this.pauseOffset = 0;
        this.duration = 5;
        this.rafId = null;
        this.audioBlob = null;
        this.blobUrl = null;

        // 检查 Web Audio API 支持
        this.supported = !!(window.AudioContext || window.webkitAudioContext);

        this._bindEvents();
    }

    _bindEvents() {
        this.playBtn.addEventListener('click', () => this.togglePlay());
        this.progressContainer.addEventListener('click', (e) => this.seek(e));

        // 进度条拖动
        const track = this.progressContainer.querySelector('.progress-track');
        track.addEventListener('mousedown', (e) => {
            const onMove = (ev) => this.seek(ev);
            const onUp = () => {
                document.removeEventListener('mousemove', onMove);
                document.removeEventListener('mouseup', onUp);
            };
            document.addEventListener('mousemove', onMove);
            document.addEventListener('mouseup', onUp);
        });
    }

    /**
     * 加载 Base64 音频数据
     */
    async load(base64Data, taskId) {
        if (!this.supported) {
            this._showFallback(base64Data, taskId);
            return;
        }

        try {
            // Base64 → ArrayBuffer
            const binaryStr = atob(base64Data);
            const bytes = new Uint8Array(binaryStr.length);
            for (let i = 0; i < binaryStr.length; i++) {
                bytes[i] = binaryStr.charCodeAt(i);
            }

            // 创建 Blob 用于下载
            this.audioBlob = new Blob([bytes.buffer], { type: 'audio/wav' });
            this.blobUrl = URL.createObjectURL(this.audioBlob);
            this.downloadBtn.href = this.blobUrl;
            this.downloadBtn.download = `synth_audio_${taskId}.wav`;
            this.downloadFallbackBtn.href = this.blobUrl;
            this.downloadFallbackBtn.download = `synth_audio_${taskId}.wav`;

            // 解码音频
            this.audioContext = new (window.AudioContext || window.webkitAudioContext)();
            this.audioBuffer = await this.audioContext.decodeAudioData(bytes.buffer);
            this.duration = this.audioBuffer.duration;

            // 更新 UI
            this.totalTimeEl.textContent = this._formatTime(this.duration);
            this.playBtn.disabled = false;
            this.stop();
            this._showPlayer();

            // 尝试自动播放
            this._tryAutoPlay();

        } catch (err) {
            console.error('AudioPlayer: 音频加载失败', err);
            this._showFallback(base64Data, taskId);
        }
    }

    async _tryAutoPlay() {
        try {
            await this.play();
        } catch (e) {
            // 浏览器自动播放被拦截，静默失败
            console.log('AudioPlayer: 自动播放被拦截，用户需手动播放');
        }
    }

    /**
     * 播放音频
     */
    async play() {
        if (!this.audioContext || !this.audioBuffer) return;

        // 如果 AudioContext 被浏览器暂停，恢复它
        if (this.audioContext.state === 'suspended') {
            await this.audioContext.resume();
        }

        this._createSource();
        this.sourceNode.start(0, this.pauseOffset);
        this.isPlaying = true;
        this.startTime = this.audioContext.currentTime - this.pauseOffset;
        this.playBtn.querySelector('.play-icon').textContent = '⏸';
        this._startAnimation();
    }

    /**
     * 暂停音频
     */
    pause() {
        if (!this.isPlaying) return;
        this.pauseOffset = this.audioContext.currentTime - this.startTime;
        if (this.sourceNode) {
            this.sourceNode.stop();
            this.sourceNode = null;
        }
        this.isPlaying = false;
        this.playBtn.querySelector('.play-icon').textContent = '▶';
        this._stopAnimation();
    }

    /**
     * 停止音频
     */
    stop() {
        if (this.sourceNode) {
            try { this.sourceNode.stop(); } catch (e) { /* 忽略 */ }
            this.sourceNode = null;
        }
        this.isPlaying = false;
        this.pauseOffset = 0;
        this.playBtn.querySelector('.play-icon').textContent = '▶';
        this._stopAnimation();
        this._updateProgress(0);
    }

    /**
     * 切换播放/暂停
     */
    togglePlay() {
        if (this.isPlaying) {
            this.pause();
        } else {
            this.play();
        }
    }

    /**
     * 跳转到指定位置
     */
    seek(event) {
        const rect = event.currentTarget.getBoundingClientRect();
        const ratio = (event.clientX - rect.left) / rect.width;
        const seekTime = ratio * this.duration;

        this.pauseOffset = seekTime;

        if (this.isPlaying) {
            // 重新开始播放
            if (this.sourceNode) {
                this.sourceNode.stop();
                this.sourceNode = null;
            }
            this._createSource();
            this.sourceNode.start(0, seekTime);
            this.startTime = this.audioContext.currentTime - seekTime;
        }

        this._updateProgress(seekTime);
    }

    _createSource() {
        this.sourceNode = this.audioContext.createBufferSource();
        this.sourceNode.buffer = this.audioBuffer;
        this.sourceNode.connect(this.audioContext.destination);
        this.sourceNode.onended = () => {
            if (this.isPlaying) {
                this.stop();
            }
        };
    }

    _startAnimation() {
        const update = () => {
            if (!this.isPlaying) return;
            const elapsed = this.audioContext.currentTime - this.startTime;
            if (elapsed >= this.duration) {
                this.stop();
                return;
            }
            this._updateProgress(elapsed);
            this.rafId = requestAnimationFrame(update);
        };
        this.rafId = requestAnimationFrame(update);
    }

    _stopAnimation() {
        if (this.rafId) {
            cancelAnimationFrame(this.rafId);
            this.rafId = null;
        }
    }

    _updateProgress(elapsed) {
        const pct = Math.min((elapsed / this.duration) * 100, 100);
        this.progressCurrent.style.width = `${pct}%`;
        this.currentTimeEl.textContent = this._formatTime(elapsed);
    }

    _formatTime(seconds) {
        const m = Math.floor(seconds / 60).toString().padStart(2, '0');
        const s = Math.floor(seconds % 60).toString().padStart(2, '0');
        return `${m}:${s}`;
    }

    _showPlayer() {
        this.container.style.display = '';
        if (this.fallbackEl) this.fallbackEl.classList.add('hidden');
    }

    _showFallback(base64Data, taskId) {
        this.container.style.display = 'none';
        if (this.fallbackEl) {
            this.fallbackEl.classList.remove('hidden');
            // 设置下载链接
            const binaryStr = atob(base64Data);
            const bytes = new Uint8Array(binaryStr.length);
            for (let i = 0; i < binaryStr.length; i++) {
                bytes[i] = binaryStr.charCodeAt(i);
            }
            const blob = new Blob([bytes.buffer], { type: 'audio/wav' });
            const url = URL.createObjectURL(blob);
            this.downloadFallbackBtn.href = url;
            this.downloadFallbackBtn.download = `synth_audio_${taskId}.wav`;
        }
    }

    /**
     * 清理资源
     */
    destroy() {
        this.stop();
        if (this.audioContext) {
            this.audioContext.close();
        }
        if (this.blobUrl) {
            URL.revokeObjectURL(this.blobUrl);
        }
    }
}