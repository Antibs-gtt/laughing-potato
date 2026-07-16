/**
 * SynthWise 主应用逻辑
 * 管理状态、API 调用、进度展示、参数渲染
 */
class SynthWiseApp {
    constructor() {
        // DOM 引用
        this.promptInput = document.getElementById('promptInput');
        this.generateBtn = document.getElementById('generateBtn');
        this.charCount = document.getElementById('charCount');
        this.statusSection = document.getElementById('statusSection');
        this.statusSteps = document.querySelectorAll('.status-step');
        this.progressFill = document.getElementById('progressFill');
        this.resultSection = document.getElementById('resultSection');
        this.errorSection = document.getElementById('errorSection');
        this.errorMessage = document.getElementById('errorMessage');
        this.errorClose = document.getElementById('errorClose');
        this.offlineBanner = document.getElementById('offlineBanner');

        // 参数面板
        this.paramsCard = document.querySelector('.params-card');
        this.paramsToggle = document.getElementById('paramsToggle');
        this.paramsBody = document.getElementById('paramsBody');

        // 状态
        this.isGenerating = false;
        this.audioPlayer = null;
        this.currentTaskId = '';
        this.currentParams = null;

        this._init();
    }

    _init() {
        // 音频播放器
        this.audioPlayer = new AudioPlayer('audioPlayer');

        // 输入事件
        this.promptInput.addEventListener('input', () => this._onInput());
        this.promptInput.addEventListener('keydown', (e) => this._onKeydown(e));

        // 生成按钮 - 300ms 防抖
        this._debouncedGenerate = this._debounce(() => this._generate(), 300);
        this.generateBtn.addEventListener('click', () => {
            if (!this.isGenerating) {
                this._debouncedGenerate();
            }
        });

        // 错误关闭
        this.errorClose.addEventListener('click', () => {
            this.errorSection.classList.add('hidden');
        });

        // 参数面板折叠/展开
        this.paramsToggle.addEventListener('click', () => {
            this.paramsCard.classList.toggle('collapsed');
        });

        // 复制参数按钮
        document.getElementById('copyParamsBtn').addEventListener('click', () => this._copyParams());

        // 导出 JSON 按钮
        document.getElementById('exportJsonBtn').addEventListener('click', () => this._exportJson());

        // 浮动关键词云初始化
        this._initKeywordCloud();

        // 离线检测
        window.addEventListener('online', () => this.offlineBanner.classList.add('hidden'));
        window.addEventListener('offline', () => this.offlineBanner.classList.remove('hidden'));

        // 初始化字符计数
        this._onInput();
    }

    // ==================== 浮动关键词云 ====================

    _initKeywordCloud() {
        const cloud = document.getElementById('keywordsCloud');
        if (!cloud) return;

        // 关键词池：涵盖所有支持的中文描述
        const keywords = [
            // 感觉/氛围
            '梦幻', '复古', '现代', '柔和', '尖锐', '清脆',
            '深沉', '漂浮', '紧张', '放松', '有力', '冰冷', '狂野', '甜美',
            // 乐器
            '弦乐', '风琴', '钟声', '铃铛', '打击', '铺底', '主音',
            '水晶', '玻璃', '木管', '铜管', '人声', '贝斯', '钢琴', '电子',
            // 情感
            '悲伤', '开心', '愤怒', '平静', '浪漫', '孤独', '神秘', '忧郁',
            // 场景
            '夜晚', '清晨', '黄昏', '海洋', '森林', '太空', '城市',
            '雨', '风', '火', '水', '山', '雾',
            // 风格
            '流行', '摇滚', '爵士', '古典', '民谣', '嘻哈', '舞曲', '氛围',
            // 季节
            '夏日', '冬日', '春天', '秋天',
            // DSP 关键词
            '温暖', '明亮', '暗淡', '模糊', '金属感', '平滑', '圆润',
            '颤动', '厚重', '空间感', '空灵', '失真', '粗粝',
            '低音', '高频', '长', '短', '快', '慢', '强', '弱',
            // 抽象/口语
            '舒服', '好听', '伤感', '恐怖', '诡异', '冰冷',
            '干净', '脏', '大', '小', '厚', '薄', '硬', '软',
        ];

        // 去重
        const unique = [...new Set(keywords)];

        // 随机打乱
        const shuffled = unique.sort(() => Math.random() - 0.5);

        // 字号与颜色选项
        const sizes = ['kw-size-xs', 'kw-size-sm', 'kw-size-md', 'kw-size-lg', 'kw-size-xl'];
        const colors = ['kw-color-purple', 'kw-color-blue', 'kw-color-pink', 'kw-color-green', 'kw-color-amber', 'kw-color-teal'];
        const floatAnims = ['floatA', 'floatB', 'floatC', 'floatD', 'floatE'];
        const driftAnims = ['driftA', 'driftB'];

        // 选择性地让部分词更大更显眼
        const prominent = ['梦幻', '复古', '温暖', '空灵', '失真', '太空', '浪漫', '夏日', '弦乐', '摇滚'];

        shuffled.forEach((kw, i) => {
            const span = document.createElement('span');
            span.className = 'keyword-float';
            span.textContent = kw;

            // 部分词更大
            const sizePool = prominent.includes(kw)
                ? ['kw-size-md', 'kw-size-lg', 'kw-size-xl']
                : ['kw-size-xs', 'kw-size-sm', 'kw-size-md'];
            span.classList.add(sizePool[i % sizePool.length]);

            // 随机颜色
            span.classList.add(colors[i % colors.length]);

            // 随机浮动动画
            const animName = floatAnims[i % floatAnims.length];
            const driftName = driftAnims[i % driftAnims.length];
            const duration = (2.5 + Math.random() * 3.5).toFixed(1);
            const delay = (Math.random() * 2).toFixed(1);
            span.style.animation = `${animName} ${duration}s ${delay}s infinite alternate ease-in-out`;

            // 部分词加水平漂移
            if (Math.random() > 0.5) {
                const driftDuration = (4 + Math.random() * 5).toFixed(1);
                span.style.animation = `${animName} ${duration}s ${delay}s infinite alternate ease-in-out, ${driftName} ${driftDuration}s ${(Math.random() * 3).toFixed(1)}s infinite alternate ease-in-out`;
            }

            // 点击填充到输入框
            span.addEventListener('click', () => {
                const current = this.promptInput.value.trim();
                this.promptInput.value = current ? `${current}、${kw}` : kw;
                this._onInput();
                this.promptInput.focus();
                // 小动画反馈
                span.style.transform = 'scale(1.4)';
                span.style.filter = 'brightness(2)';
                setTimeout(() => {
                    span.style.transform = '';
                    span.style.filter = '';
                }, 300);
            });

            cloud.appendChild(span);
        });
    }

    // ==================== 输入处理 ====================

    _onInput() {
        const len = this.promptInput.value.length;
        this.charCount.textContent = len;
        this.charCount.style.color = len > 180 ? 'var(--warning)' : 'var(--text-muted)';
    }

    _onKeydown(e) {
        if (e.key === 'Enter' && !e.shiftKey && !this.isGenerating) {
            e.preventDefault();
            this._debouncedGenerate();
        }
    }

    _validateInput() {
        const text = this.promptInput.value.trim();
        if (!text) {
            this._showError('请描述您想要的音色，例如：温暖、厚实的低音');
            return false;
        }
        if (text.length < 2) {
            this._showError('请提供更详细的音色描述，2-200字为宜');
            return false;
        }
        if (!navigator.onLine) {
            this._showError('网络连接已断开，请检查网络后重试');
            return false;
        }
        return true;
    }

    // ==================== 核心生成流程 ====================

    async _generate() {
        if (!this._validateInput()) return;

        // 重置状态
        this.isGenerating = true;
        this._setLoading(true);
        this.errorSection.classList.add('hidden');
        this.resultSection.classList.add('hidden');
        this.statusSection.classList.remove('hidden');

        // 生成 task_id
        this.currentTaskId = this._uuidv4();
        const promptText = this.promptInput.value.trim();

        // 模拟进度更新
        this._setStep('parse');
        this._setProgress(10);

        try {
            // 模拟进度: 解析→映射
            await this._delay(800);
            this._setStep('map');
            this._setProgress(35);

            await this._delay(600);

            // 发起 API 请求
            this._setStep('synthesize');
            this._setProgress(50);

            const response = await fetch('/api/v1/synth/generate', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    prompt_text: promptText,
                    task_id: this.currentTaskId,
                }),
            });

            const data = await response.json();

            if (!response.ok || data.code !== 200) {
                throw new Error(data.msg || '生成失败');
            }

            this._setProgress(85);

            // 处理结果
            const result = data.data;

            // 检查模糊输入
            if (result.explanation && result.explanation.includes('描述较为宽泛')) {
                this._showError(result.explanation);
                this._resetState();
                return;
            }

            // 保存参数
            this.currentParams = result;

            // 渲染参数面板
            this._renderParams(result);
            this._renderSignalFlow(result.signal_flow || '');
            this._renderExplanation(result.explanation || '');

            // 加载音频
            if (result.audio_base64) {
                await this.audioPlayer.load(result.audio_base64, this.currentTaskId);
            } else {
                this._showError('音频合成失败，已生成的参数如下');
                // 仍然显示参数
            }

            // 完成
            this._setStep('complete');
            this._setProgress(100);
            await this._delay(500);

            // 显示结果
            this.resultSection.classList.remove('hidden');
            this.resultSection.classList.add('fade-in');

        } catch (err) {
            const msg = err.message || '服务错误，请稍后重试';
            this._showError(msg);
        } finally {
            this._resetState();
        }
    }

    // ==================== 参数渲染 ====================

    _renderParams(result) {
        const params = result.dsp_parameters || {};

        // 滤波器
        const filter = params.filter || {};
        document.getElementById('paramFilterType').textContent = filter.type || '—';
        document.getElementById('paramCutoff').textContent = filter.cutoff_freq
            ? `${(filter.cutoff_freq / 1000).toFixed(1)} kHz`
            : '—';
        document.getElementById('paramResonance').textContent = filter.resonance != null
            ? filter.resonance.toFixed(2)
            : '—';

        // ADSR
        const adsr = params.adsr || {};
        document.getElementById('paramAttack').textContent = adsr.attack != null
            ? `${adsr.attack} ms`
            : '—';
        document.getElementById('paramDecay').textContent = adsr.decay != null
            ? `${adsr.decay} ms`
            : '—';
        document.getElementById('paramSustain').textContent = adsr.sustain != null
            ? `${adsr.sustain} dB`
            : '—';
        document.getElementById('paramRelease').textContent = adsr.release != null
            ? `${adsr.release} ms`
            : '—';

        // LFO
        const lfo = params.lfo || {};
        const lfoGroup = document.getElementById('lfoGroup');
        if (lfo.depth && lfo.depth > 0) {
            lfoGroup.style.display = '';
            document.getElementById('paramLfoWaveform').textContent = lfo.waveform || 'sine';
            document.getElementById('paramLfoRate').textContent = lfo.rate != null
                ? `${lfo.rate} Hz`
                : '—';
            document.getElementById('paramLfoDepth').textContent = lfo.depth != null
                ? `${lfo.depth}%`
                : '—';
        } else {
            lfoGroup.style.display = 'none';
        }

        // 效果器
        const effects = params.effects || [];
        const effectsGroup = document.getElementById('effectsGroup');
        const effectsList = document.getElementById('effectsList');
        if (effects.length > 0) {
            effectsGroup.style.display = '';
            effectsList.innerHTML = effects.map(e => `
                <div class="param-row">
                    <span class="param-label">${e.type || '效果器'} (${e.room || 'medium'})</span>
                    <span class="param-value">Decay: ${e.decay || 0}s</span>
                </div>
            `).join('');
        } else {
            effectsGroup.style.display = 'none';
        }
    }

    _renderSignalFlow(flowStr) {
        const container = document.getElementById('signalFlowDisplay');
        if (!flowStr) return;

        const parts = flowStr.split('→').map(s => s.trim()).filter(Boolean);
        container.innerHTML = parts.map((part, i) => {
            const html = `<span class="signal-node">${this._escapeHtml(part)}</span>`;
            if (i < parts.length - 1) {
                return html + '<span class="signal-arrow">→</span>';
            }
            return html;
        }).join('');
    }

    _renderExplanation(text) {
        document.getElementById('explanationText').textContent = text;
        const card = document.getElementById('explanationCard');
        if (text) {
            card.style.display = '';
        } else {
            card.style.display = 'none';
        }
    }

    // ==================== 参数操作 ====================

    async _copyParams() {
        if (!this.currentParams) return;
        const text = JSON.stringify(this.currentParams.dsp_parameters, null, 2);
        try {
            await navigator.clipboard.writeText(text);
            this._flashButton(document.getElementById('copyParamsBtn'), '已复制 ✓');
        } catch {
            // Fallback
            const ta = document.createElement('textarea');
            ta.value = text;
            document.body.appendChild(ta);
            ta.select();
            document.execCommand('copy');
            document.body.removeChild(ta);
            this._flashButton(document.getElementById('copyParamsBtn'), '已复制 ✓');
        }
    }

    _exportJson() {
        if (!this.currentParams) return;
        const exportData = {
            export_time: new Date().toISOString(),
            prompt: this.promptInput.value.trim(),
            dsp_parameters: this.currentParams.dsp_parameters,
            signal_flow: this.currentParams.signal_flow,
        };
        const json = JSON.stringify(exportData, null, 2);
        const blob = new Blob([json], { type: 'application/json' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `synth_preset_${Date.now()}.json`;
        a.click();
        URL.revokeObjectURL(url);
        this._flashButton(document.getElementById('exportJsonBtn'), '已导出 ✓');
    }

    // ==================== UI 状态管理 ====================

    _setStep(stepName) {
        const steps = ['parse', 'map', 'synthesize', 'complete'];
        const idx = steps.indexOf(stepName);
        this.statusSteps.forEach((step, i) => {
            step.classList.remove('active', 'done');
            if (i < idx) step.classList.add('done');
            if (i === idx) step.classList.add('active');
        });
    }

    _setProgress(pct) {
        this.progressFill.style.width = `${Math.min(pct, 100)}%`;
    }

    _setLoading(loading) {
        this.isGenerating = loading;
        if (loading) {
            this.generateBtn.classList.add('loading');
            this.generateBtn.disabled = true;
            this.generateBtn.querySelector('.btn-text').textContent = '生成中';
        } else {
            this.generateBtn.classList.remove('loading');
            this.generateBtn.disabled = false;
            this.generateBtn.querySelector('.btn-text').textContent = '生成音色';
        }
    }

    _resetState() {
        this._setLoading(false);
        setTimeout(() => {
            this.statusSection.classList.add('hidden');
        }, 800);
    }

    _showError(msg) {
        this.errorMessage.textContent = msg;
        this.errorSection.classList.remove('hidden');
        this.errorSection.classList.add('fade-in');
    }

    _flashButton(btn, text) {
        const original = btn.textContent;
        btn.textContent = text;
        btn.style.color = 'var(--success)';
        setTimeout(() => {
            btn.textContent = original;
            btn.style.color = '';
        }, 2000);
    }

    // ==================== 工具方法 ====================

    _uuidv4() {
        return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, c => {
            const r = Math.random() * 16 | 0;
            const v = c === 'x' ? r : (r & 0x3 | 0x8);
            return v.toString(16);
        });
    }

    _delay(ms) {
        return new Promise(resolve => setTimeout(resolve, ms));
    }

    _debounce(fn, delay) {
        let timer;
        return (...args) => {
            clearTimeout(timer);
            timer = setTimeout(() => fn.apply(this, args), delay);
        };
    }

    _escapeHtml(str) {
        const div = document.createElement('div');
        div.textContent = str;
        return div.innerHTML;
    }
}

// ==================== 启动应用 ====================
document.addEventListener('DOMContentLoaded', () => {
    window.app = new SynthWiseApp();
});