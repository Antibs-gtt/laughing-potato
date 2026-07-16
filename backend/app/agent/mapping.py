"""
SynthWise 内置 DSP 关键词→参数映射规则库
当 LLM API 不可用时作为降级后备引擎
覆盖 80+ 关键词，支持简单抽象描述
"""
import re
import hashlib
from typing import Optional


# ========== 不支持的关键词及替代建议 ==========
UNSUPPORTED_KEYWORDS: dict[str, list[str]] = {
    "3d环绕": ["空间感", "混响"],
    "3d音效": ["空间感", "混响"],
    "杜比全景声": ["空间感", "空灵"],
    "全景声": ["空间感", "空灵"],
    "全息音效": ["空灵", "空间感"],
    "全息": ["空灵", "空间感"],
    "8d音效": ["空间感"],
    "环绕": ["空间感", "混响"],
}

# ========== 音色关键词 → DSP 参数映射 ==========
KEYWORD_MAPPING: dict[str, dict] = {
    # ==================== 滤波器类 ====================
    "温暖": {
        "filter": {"type": "LPF", "cutoff_freq": 3200, "resonance": 0.45},
        "explain": "使用低通滤波器(LPF)截止频率3.2kHz，衰减高频使音色柔和温暖",
    },
    "明亮": {
        "filter": {"type": "HPF", "cutoff_freq": 6500, "resonance": 0.3},
        "explain": "使用高通滤波器(HPF)截止频率6.5kHz，保留高频使音色明亮清晰",
    },
    "暗淡": {
        "filter": {"type": "LPF", "cutoff_freq": 1500, "resonance": 0.2},
        "explain": "使用低通滤波器(LPF)截止频率1.5kHz，大幅衰减高频使音色暗淡朦胧",
    },
    "模糊": {
        "filter": {"type": "LPF", "cutoff_freq": 1200, "resonance": 0.1},
        "explain": "使用低通滤波器(LPF)截止频率1.2kHz，显著降低清晰度产生模糊感",
    },
    "金属感": {
        "filter": {"type": "BPF", "cutoff_freq": 3500, "resonance": 0.9},
        "explain": "使用带通滤波器(BPF)中心频率3.5kHz配合高共振，产生金属质感",
    },
    "平滑": {
        "filter": {"type": "LPF", "cutoff_freq": 2500, "resonance": 0.15},
        "explain": "使用低通滤波器(LPF)，极低共振，音色平滑圆润",
    },
    "圆润": {
        "filter": {"type": "LPF", "cutoff_freq": 2800, "resonance": 0.2},
        "explain": "使用低通滤波器(LPF)截止频率2.8kHz，减少刺耳高频保留圆润中频",
    },

    # ==================== 调制类 ====================
    "颤动": {
        "lfo": {"rate": 6, "depth": 25, "waveform": "sine"},
        "explain": "使用6Hz正弦波LFO调制音高，深度25%，产生颤动/颤音效果",
    },
    "颤音": {
        "lfo": {"rate": 6, "depth": 25, "waveform": "sine"},
        "explain": "使用6Hz正弦波LFO调制音高，深度25%，产生颤音效果",
    },
    "厚重": {
        "adsr": {"attack": 20, "decay": 300, "sustain": -3, "release": 900},
        "explain": "设置较慢起音(20ms)和长释音(900ms)，配合失谐叠加使音色厚重",
    },

    # ==================== 效果器类 ====================
    "空间感": {
        "effects": [{"type": "reverb", "room": "medium", "decay": 2.0}],
        "explain": "使用中型房间混响，衰减2.0秒，营造空间感",
    },
    "空灵": {
        "effects": [{"type": "reverb", "room": "large", "decay": 2.8}],
        "explain": "使用大型房间混响配合长衰减(2.8秒)，营造空灵飘渺的氛围感",
    },
    "失真": {
        "adsr": {"attack": 5, "decay": 150, "sustain": -1, "release": 300},
        "explain": "使用快速起音和较高维持电平，配合波形塑形产生失真质感",
    },
    "粗粝": {
        "adsr": {"attack": 3, "decay": 100, "sustain": -2, "release": 250},
        "explain": "使用极快起音(3ms)和短释音(250ms)，产生粗粝质感",
    },

    # ==================== 乐器类 ====================
    "钢琴": {
        "adsr": {"attack": 5, "decay": 500, "sustain": -8, "release": 1500},
        "filter": {"type": "LPF", "cutoff_freq": 8000, "resonance": 0.1},
        "explain": "模拟钢琴: 快速起音、中等衰减、长自然释音、宽广频率响应",
    },
    "电子": {
        "filter": {"type": "LPF", "cutoff_freq": 5000, "resonance": 0.55},
        "explain": "使用中等共振的低通滤波，保留电子乐特征频率，产生电子音色质感",
    },
    "低音": {
        "filter": {"type": "LPF", "cutoff_freq": 2500, "resonance": 0.4},
        "explain": "强化低频段，截止频率2.5kHz，突出低音厚重感",
    },
    "高频": {
        "filter": {"type": "HPF", "cutoff_freq": 4000, "resonance": 0.2},
        "explain": "高通滤波截止频率4kHz，衰减低频突出高频细节",
    },

    # ==================== 🆕 感觉/氛围类 ====================
    "梦幻": {
        "filter": {"type": "LPF", "cutoff_freq": 4000, "resonance": 0.3},
        "effects": [{"type": "reverb", "room": "large", "decay": 2.8}],
        "lfo": {"rate": 5, "depth": 15, "waveform": "sine"},
        "explain": "大型混响+轻微LFO调制，营造梦幻飘渺氛围",
    },
    "复古": {
        "filter": {"type": "LPF", "cutoff_freq": 3500, "resonance": 0.6},
        "adsr": {"attack": 8, "decay": 250, "sustain": -4, "release": 400},
        "explain": "模拟经典模拟合成器: 中低通滤波+明显共振+温暖衰减",
    },
    "现代": {
        "filter": {"type": "HPF", "cutoff_freq": 2000, "resonance": 0.2},
        "adsr": {"attack": 5, "decay": 150, "sustain": -5, "release": 300},
        "explain": "干净明亮、快速响应、精准控制的现代数字音色",
    },
    "柔和": {
        "filter": {"type": "LPF", "cutoff_freq": 2800, "resonance": 0.1},
        "adsr": {"attack": 25, "decay": 400, "sustain": -7, "release": 800},
        "explain": "缓慢起音+低通滤波+低共振，产生极度柔和的音色",
    },
    "尖锐": {
        "filter": {"type": "HPF", "cutoff_freq": 7000, "resonance": 0.5},
        "adsr": {"attack": 2, "decay": 80, "sustain": -2, "release": 150},
        "explain": "高通7kHz+极快起音，产生尖锐穿透力强的音色",
    },
    "清脆": {
        "filter": {"type": "HPF", "cutoff_freq": 3000, "resonance": 0.35},
        "adsr": {"attack": 3, "decay": 200, "sustain": -8, "release": 400},
        "explain": "高通滤波+快速起音，模拟清脆玲珑的音色质感",
    },
    "深沉": {
        "filter": {"type": "LPF", "cutoff_freq": 1800, "resonance": 0.3},
        "adsr": {"attack": 15, "decay": 350, "sustain": -3, "release": 1000},
        "explain": "低截止频率+慢释音，营造深沉厚重的低音氛围",
    },
    "漂浮": {
        "filter": {"type": "LPF", "cutoff_freq": 5000, "resonance": 0.2},
        "effects": [{"type": "reverb", "room": "large", "decay": 2.5}],
        "lfo": {"rate": 5, "depth": 20, "waveform": "sine"},
        "adsr": {"attack": 30, "decay": 500, "sustain": -4, "release": 2000},
        "explain": "极慢起音+大幅LFO+大混响，营造漂浮失重感",
    },
    "紧张": {
        "filter": {"type": "BPF", "cutoff_freq": 4000, "resonance": 0.8},
        "lfo": {"rate": 7, "depth": 28, "waveform": "sine"},
        "adsr": {"attack": 2, "decay": 100, "sustain": -1, "release": 200},
        "explain": "快速LFO+高共振带通+短促包络，营造紧张不安感",
    },
    "放松": {
        "filter": {"type": "LPF", "cutoff_freq": 3000, "resonance": 0.15},
        "effects": [{"type": "reverb", "room": "medium", "decay": 2.2}],
        "adsr": {"attack": 20, "decay": 300, "sustain": -6, "release": 1200},
        "explain": "柔和滤波+舒适混响+缓慢包络，营造放松舒缓的感觉",
    },
    "有力": {
        "adsr": {"attack": 3, "decay": 200, "sustain": -2, "release": 350},
        "filter": {"type": "LPF", "cutoff_freq": 6000, "resonance": 0.4},
        "explain": "快速起音+较高维持电平+宽广频率，产生有力量感的音色",
    },
    "冰冷": {
        "filter": {"type": "HPF", "cutoff_freq": 5000, "resonance": 0.55},
        "lfo": {"rate": 5, "depth": 10, "waveform": "sine"},
        "explain": "高通滤波+冷峻共振+微颤LFO，营造冰冷数字质感",
    },
    "狂野": {
        "filter": {"type": "BPF", "cutoff_freq": 3000, "resonance": 0.9},
        "lfo": {"rate": 7, "depth": 30, "waveform": "sine"},
        "adsr": {"attack": 2, "decay": 120, "sustain": -2, "release": 250},
        "explain": "高共振带通+最大LFO+激烈包络，狂野不羁的音色",
    },
    "甜美": {
        "filter": {"type": "LPF", "cutoff_freq": 4500, "resonance": 0.25},
        "adsr": {"attack": 8, "decay": 300, "sustain": -5, "release": 600},
        "effects": [{"type": "reverb", "room": "small", "decay": 1.5}],
        "explain": "温和滤波+微小混响+平滑包络，产生甜美悦耳的音色",
    },

    # ==================== 🆕 乐器/音源类 ====================
    "弦乐": {
        "adsr": {"attack": 40, "decay": 400, "sustain": -4, "release": 1200},
        "filter": {"type": "LPF", "cutoff_freq": 4000, "resonance": 0.2},
        "lfo": {"rate": 5, "depth": 12, "waveform": "sine"},
        "explain": "慢起音+持续振动+温和滤波，模拟弦乐拉奏感",
    },
    "风琴": {
        "adsr": {"attack": 20, "decay": 200, "sustain": -2, "release": 500},
        "filter": {"type": "LPF", "cutoff_freq": 3500, "resonance": 0.5},
        "explain": "持续维持电平+中等共振，模拟风琴持续音色",
    },
    "钟声": {
        "adsr": {"attack": 1, "decay": 1000, "sustain": -12, "release": 2500},
        "filter": {"type": "BPF", "cutoff_freq": 3000, "resonance": 0.6},
        "explain": "瞬间起音+长衰减+带通滤波，模拟钟声敲击音色",
    },
    "铃铛": {
        "adsr": {"attack": 1, "decay": 600, "sustain": -10, "release": 1200},
        "filter": {"type": "HPF", "cutoff_freq": 5000, "resonance": 0.5},
        "explain": "极快起音+高频强调+长衰减，模拟清脆铃铛声",
    },
    "打击": {
        "adsr": {"attack": 1, "decay": 80, "sustain": -15, "release": 100},
        "filter": {"type": "LPF", "cutoff_freq": 6000, "resonance": 0.3},
        "explain": "瞬间起音+极短释音，模拟打击乐瞬态",
    },
    "铺底": {
        "adsr": {"attack": 35, "decay": 500, "sustain": -3, "release": 2000},
        "filter": {"type": "LPF", "cutoff_freq": 2500, "resonance": 0.2},
        "effects": [{"type": "reverb", "room": "large", "decay": 2.5}],
        "explain": "极慢起音+长释音+大混响，适合做背景铺底(Pad)",
    },
    "主音": {
        "adsr": {"attack": 5, "decay": 200, "sustain": -4, "release": 400},
        "filter": {"type": "LPF", "cutoff_freq": 6000, "resonance": 0.4},
        "explain": "快速响应+突出中高频+适度释音，适合旋律主音(Lead)",
    },
    "水晶": {
        "filter": {"type": "HPF", "cutoff_freq": 6000, "resonance": 0.5},
        "adsr": {"attack": 2, "decay": 300, "sustain": -8, "release": 600},
        "explain": "高频强调+快速起音+清亮衰减，模拟水晶般透明音色",
    },
    "玻璃": {
        "filter": {"type": "BPF", "cutoff_freq": 5000, "resonance": 0.8},
        "adsr": {"attack": 1, "decay": 400, "sustain": -10, "release": 800},
        "explain": "高共振带通+极快起音，模拟玻璃敲击般清脆音色",
    },
    "木管": {
        "filter": {"type": "LPF", "cutoff_freq": 3000, "resonance": 0.3},
        "adsr": {"attack": 15, "decay": 250, "sustain": -5, "release": 500},
        "lfo": {"rate": 5, "depth": 10, "waveform": "sine"},
        "explain": "中低频强调+适度起音+微LFO，模拟木管乐器温暖音色",
    },
    "铜管": {
        "filter": {"type": "LPF", "cutoff_freq": 5000, "resonance": 0.5},
        "adsr": {"attack": 10, "decay": 250, "sustain": -3, "release": 400},
        "explain": "快速起音+明亮滤波+高共振，模拟铜管嘹亮音色",
    },
    "人声": {
        "filter": {"type": "BPF", "cutoff_freq": 2500, "resonance": 0.35},
        "adsr": {"attack": 12, "decay": 300, "sustain": -5, "release": 600},
        "lfo": {"rate": 5, "depth": 8, "waveform": "sine"},
        "explain": "人声频段带通滤波+自然颤音，模拟人声哼唱质感",
    },
    "贝斯": {
        "filter": {"type": "LPF", "cutoff_freq": 2000, "resonance": 0.45},
        "adsr": {"attack": 5, "decay": 250, "sustain": -3, "release": 350},
        "explain": "低频专注+快速响应+饱满维持，模拟电贝斯音色",
    },

    # ==================== 🆕 形容词 → 参数增强 ====================
    "大": {
        "effects": [{"type": "reverb", "room": "large", "decay": 2.5}],
        "explain": "大空间混响，营造宏大空旷的声场",
    },
    "小": {
        "effects": [{"type": "reverb", "room": "small", "decay": 1.2}],
        "explain": "小空间混响，营造亲密紧致的声场",
    },
    "快": {
        "adsr": {"attack": 2, "decay": 80, "release": 150},
        "explain": "极快响应，音色干脆利落",
    },
    "慢": {
        "adsr": {"attack": 40, "decay": 500, "release": 2500},
        "explain": "缓慢展开，音色徐徐浮现",
    },
    "强": {
        "adsr": {"sustain": -1, "attack": 3},
        "explain": "强力维持，音色饱满有力",
    },
    "弱": {
        "adsr": {"sustain": -12, "attack": 25},
        "explain": "轻柔表现，音色细微脆弱",
    },
    "长": {
        "adsr": {"release": 3000, "decay": 600},
        "explain": "长释音，音符延绵不绝",
    },
    "短": {
        "adsr": {"attack": 1, "decay": 60, "release": 80},
        "explain": "短促音色，干净利落",
    },
}


# ========== 语义联想映射：抽象词 → 具体关键词 ==========
SEMANTIC_MAP: dict[str, list[str]] = {
    # "好听" → 温暖+平滑
    "好听": ["温暖", "平滑"],
    "舒服": ["柔和", "放松"],
    "舒适": ["柔和", "放松"],
    "动听": ["温暖", "平滑"],
    "悦耳": ["甜美", "平滑"],

    # 情感类
    "悲伤": ["暗淡", "深沉", "柔和"],
    "伤感": ["暗淡", "柔和", "弦乐"],
    "忧郁": ["暗淡", "模糊", "深沉"],
    "开心": ["明亮", "甜美", "清脆"],
    "快乐": ["明亮", "甜美"],
    "兴奋": ["明亮", "有力", "快"],
    "激动": ["明亮", "有力", "快"],
    "愤怒": ["失真", "尖锐", "狂野"],
    "平静": ["放松", "柔和", "弱"],
    "安宁": ["放松", "柔和", "铺底"],
    "浪漫": ["甜美", "梦幻", "弦乐"],
    "温柔": ["柔和", "甜美", "弱"],
    "孤独": ["暗淡", "空灵", "深沉"],
    "神秘": ["梦幻", "空灵", "模糊"],
    "恐怖": ["暗淡", "紧张", "深沉"],
    "诡异": ["紧张", "模糊", "金属感"],

    # 场景类
    "夜晚": ["暗淡", "深沉", "放松"],
    "清晨": ["明亮", "清脆", "甜美"],
    "黄昏": ["温暖", "柔和", "复古"],
    "海洋": ["空灵", "漂浮", "深沉"],
    "森林": ["柔和", "木管", "空间感"],
    "太空": ["空灵", "漂浮", "冰冷"],
    "城市": ["现代", "电子", "有力"],
    "自然": ["柔和", "木管", "放松"],
    "雨": ["柔和", "暗淡", "放松"],
    "风": ["漂浮", "空灵", "弱"],
    "火": ["失真", "狂野", "温暖"],
    "水": ["圆润", "平滑", "空间感"],
    "山": ["深沉", "厚重", "大"],
    "雾": ["模糊", "空灵", "弱"],

    # 季节类
    "夏日": ["温暖", "明亮", "甜美", "空间感"],
    "夏天": ["温暖", "明亮", "甜美"],
    "夏季": ["温暖", "明亮", "甜美"],
    "春日": ["甜美", "清脆", "明亮", "空间感"],
    "春天": ["甜美", "清脆", "明亮"],
    "春季": ["甜美", "清脆", "明亮"],
    "秋日": ["温暖", "暗淡", "复古"],
    "秋天": ["温暖", "暗淡", "复古"],
    "秋季": ["温暖", "暗淡", "复古"],
    "冬日": ["冰冷", "暗淡", "柔和"],
    "冬天": ["冰冷", "暗淡", "柔和"],
    "冬季": ["冰冷", "暗淡", "柔和"],

    # 风格类
    "流行": ["温暖", "平滑", "现代"],
    "摇滚": ["失真", "有力", "狂野"],
    "爵士": ["温暖", "圆润", "复古"],
    "古典": ["钢琴", "弦乐", "圆润"],
    "民谣": ["温暖", "圆润", "复古", "明亮"],
    "电子乐": ["电子", "现代", "空间感"],
    "嘻哈": ["低音", "有力", "深沉"],
    "舞曲": ["明亮", "有力", "快"],
    "氛围": ["铺底", "空灵", "漂浮"],
    "环境": ["铺底", "放松", "空间感"],
    "合成器": ["电子", "复古", "金属感"],
    "芯片": ["电子", "尖锐", "清脆"],

    # 质感类
    "干净": ["平滑", "现代", "明亮"],
    "脏": ["失真", "粗粝", "复古"],
    "宽": ["空间感", "大", "铺底"],
    "窄": ["小", "短", "打击"],
    "厚": ["厚重", "深沉", "低音"],
    "薄": ["高频", "明亮", "弱"],
    "硬": ["尖锐", "有力", "金属感"],
    "软": ["柔和", "平滑", "弱"],
    "冷": ["冰冷", "明亮", "电子"],
    "热": ["温暖", "失真", "复古"],
    "干": ["短", "小"],
    "湿": ["空间感", "大", "空灵"],
    "亮": ["明亮", "高频", "清脆"],
    "暗": ["暗淡", "模糊", "深沉"],
    "轻": ["弱", "短", "小"],
    "重": ["厚重", "强", "低音"],

    # 简单口语
    "还行": ["温暖", "平滑"],
    "不错": ["温暖", "明亮"],
    "随便": ["平滑", "柔和"],
    "试试": ["温暖", "电子"],
    "随便来一个": ["电子", "现代", "空间感"],
    "来一个": ["电子", "空间感"],
    "生成一个": ["温暖", "平滑"],
}


# ========== 英文关键词别名 ==========
ENGLISH_ALIASES: dict[str, str] = {
    # 滤波器
    "warm": "温暖", "bright": "明亮", "dark": "暗淡", "blur": "模糊",
    "metal": "金属感", "metallic": "金属感", "smooth": "平滑", "round": "圆润",
    # 调制
    "tremolo": "颤动", "vibrato": "颤动", "thick": "厚重", "heavy": "厚重",
    # 效果
    "spatial": "空间感", "space": "空间感", "ethereal": "空灵", "ambient": "空灵",
    "distortion": "失真", "distorted": "失真", "rough": "粗粝", "gritty": "粗粝",
    # 乐器
    "piano": "钢琴", "electronic": "电子", "bass": "低音", "treble": "高频",
    # 感觉
    "dreamy": "梦幻", "dream": "梦幻", "retro": "复古", "vintage": "复古",
    "modern": "现代", "soft": "柔和", "sharp": "尖锐", "crisp": "清脆",
    "deep": "深沉", "floating": "漂浮", "tense": "紧张", "relax": "放松",
    "relaxing": "放松", "powerful": "有力", "cold": "冰冷", "wild": "狂野",
    "sweet": "甜美",
    # 乐器英文
    "strings": "弦乐", "string": "弦乐", "organ": "风琴", "bell": "钟声",
    "bells": "铃铛", "percussion": "打击", "pad": "铺底", "lead": "主音",
    "crystal": "水晶", "glass": "玻璃", "wood": "木管", "brass": "铜管",
    "voice": "人声", "vocal": "人声",
    # 形容词
    "big": "大", "large": "大", "small": "小", "fast": "快", "slow": "慢",
    "strong": "强", "weak": "弱", "long": "长", "short": "短",
    # 情感
    "sad": "悲伤", "happy": "开心", "angry": "愤怒", "calm": "平静",
    "romantic": "浪漫", "gentle": "温柔", "lonely": "孤独", "mysterious": "神秘",
    "scary": "恐怖", "creepy": "诡异",
    # 场景
    "night": "夜晚", "morning": "清晨", "sunset": "黄昏", "ocean": "海洋",
    "forest": "森林", "space": "太空", "city": "城市", "nature": "自然",
    "rain": "雨", "wind": "风", "fire": "火", "water": "水",
    "mountain": "山", "fog": "雾",
    # 风格
    "pop": "流行", "rock": "摇滚", "jazz": "爵士", "classical": "古典",
    "summer": "夏日", "winter": "冬日", "spring": "春日", "autumn": "秋日",
    "folk": "民谣", "electronic": "电子乐", "hiphop": "嘻哈", "hip-hop": "嘻哈",
    "dance": "舞曲", "ambient": "氛围", "synth": "合成器", "chiptune": "芯片",
    "8bit": "芯片",
    # 质感
    "clean": "干净", "dirty": "脏", "wide": "宽", "narrow": "窄",
    "hard": "硬", "cold": "冷", "hot": "热", "dry": "干", "wet": "湿",
}


# ========== 核心函数 ==========

def clip_parameters(params: dict) -> dict:
    """将参数裁剪至物理合法范围"""
    if "filter" in params:
        f = params["filter"]
        if "cutoff_freq" in f:
            f["cutoff_freq"] = max(100, min(22050, f["cutoff_freq"]))
        if "resonance" in f:
            f["resonance"] = max(0.0, min(1.0, f["resonance"]))

    if "adsr" in params:
        a = params["adsr"]
        if "attack" in a:
            a["attack"] = max(1, min(500, a["attack"]))
        if "decay" in a:
            a["decay"] = max(10, min(2000, a["decay"]))
        if "sustain" in a:
            a["sustain"] = max(-20.0, min(0.0, a["sustain"]))
        if "release" in a:
            a["release"] = max(50, min(5000, a["release"]))

    if "lfo" in params:
        l = params["lfo"]
        if "rate" in l:
            l["rate"] = max(5, min(7, l["rate"]))
        if "depth" in l:
            l["depth"] = max(0, min(30, l["depth"]))

    if "effects" in params:
        for e in params["effects"]:
            if "decay" in e:
                e["decay"] = max(1.0, min(3.0, e["decay"]))
            if "room" in e:
                if e["room"] not in ("small", "medium", "large"):
                    e["room"] = "medium"

    return params


def check_unsupported(text: str) -> Optional[tuple[str, list[str]]]:
    """检查输入中是否包含不支持的关键词"""
    for word, suggestions in UNSUPPORTED_KEYWORDS.items():
        if word.lower() in text.lower():
            return word, suggestions
    return None


def extract_keywords(text: str) -> list[str]:
    """
    从文本中提取音色关键词（支持中英文+语义联想）
    优先级: 语义联想 → 英文别名(+二次语义展开) → 中文直接匹配(+二次语义展开)
    """
    found = []
    text_lower = text.lower()
    text_stripped = text.strip()

    # Step 1: 语义联想 —— 抽象描述 → 具体关键词
    for semantic_word, mapped_keywords in SEMANTIC_MAP.items():
        if semantic_word in text_stripped or semantic_word in text_lower:
            for kw in mapped_keywords:
                if kw not in found:
                    found.append(kw)

    # Step 2: 英文别名 → 中文关键词（然后触发二次语义联想）
    for eng_word, cn_keyword in ENGLISH_ALIASES.items():
        if eng_word in text_lower and cn_keyword not in found:
            found.append(cn_keyword)
            # 二次语义联想
            if cn_keyword in SEMANTIC_MAP:
                for expanded_kw in SEMANTIC_MAP[cn_keyword]:
                    if expanded_kw not in found:
                        found.append(expanded_kw)

    # Step 3: 中文关键词直接匹配（同样触发二次语义联想）
    sorted_keywords = sorted(KEYWORD_MAPPING.keys(), key=len, reverse=True)
    for keyword in sorted_keywords:
        if keyword in text and keyword not in found:
            found.append(keyword)
            if keyword in SEMANTIC_MAP:
                for expanded_kw in SEMANTIC_MAP[keyword]:
                    if expanded_kw not in found:
                        found.append(expanded_kw)

    return found


def map_keywords_to_params(keywords: list[str]) -> dict:
    """
    将关键词列表映射为 DSP 参数
    后续关键词的参数会覆盖前面的（可叠加组合）
    """
    # 根据有无关键词设置不同的默认值
    if keywords:
        params = {
            "filter": {"type": "LPF", "cutoff_freq": 3500, "resonance": 0.3},
            "adsr": {"attack": 10, "decay": 200, "sustain": -6, "release": 500},
            "lfo": {"rate": 6, "depth": 0, "waveform": "sine"},
            "effects": [],
        }
    else:
        # 无关键词时使用更丰富的默认值
        params = {
            "filter": {"type": "LPF", "cutoff_freq": 3500, "resonance": 0.3},
            "adsr": {"attack": 10, "decay": 250, "sustain": -5, "release": 600},
            "lfo": {"rate": 6, "depth": 0, "waveform": "sine"},
            "effects": [{"type": "reverb", "room": "medium", "decay": 1.8}],
        }

    # 叠加每个关键词的映射
    for keyword in keywords:
        mapping = KEYWORD_MAPPING.get(keyword, {})
        if "filter" in mapping:
            params["filter"].update(mapping["filter"])
        if "adsr" in mapping:
            params["adsr"].update(mapping["adsr"])
        if "lfo" in mapping:
            params["lfo"].update(mapping["lfo"])
        if "effects" in mapping:
            for effect in mapping["effects"]:
                existing = next(
                    (e for e in params["effects"] if e["type"] == effect["type"]),
                    None,
                )
                if existing:
                    existing.update(effect)
                else:
                    params["effects"].append(effect)

    return clip_parameters(params)


def generate_explanation(keywords: list[str], params: dict) -> str:
    """生成参数解释文本"""
    parts = []
    for keyword in keywords:
        mapping = KEYWORD_MAPPING.get(keyword, {})
        explain = mapping.get("explain", "")
        if explain:
            parts.append(f"根据'{keyword}'，{explain}")
        else:
            parts.append(f"根据'{keyword}'的描述感受，调整了合成器参数")

    if not parts:
        parts.append("根据您的整体描述感受，生成了以下合成器参数配置")

    return "。".join(parts) + "。"


def generate_signal_flow(params: dict) -> str:
    """根据参数生成信号流描述"""
    flow = ["VCO"]

    ftype = params.get("filter", {}).get("type", "LPF")
    flow.append(f"VCF({ftype})")

    flow.append("VCA")

    for effect in params.get("effects", []):
        etype = effect.get("type", "")
        if etype == "reverb":
            room = effect.get("room", "medium")
            flow.append(f"Reverb({room})")

    flow.append("OUT")
    return " → ".join(flow)


def is_vague_input(text: str) -> bool:
    """
    判断输入是否完全无法解析
    现在语义联想覆盖了大量抽象词，所以很难触发模糊判定
    只有真正无意义的随机字符才算模糊
    """
    stripped = text.strip()
    keywords = extract_keywords(stripped)
    # 有语义联想后，几乎所有合理输入都能匹配到关键词
    # 只有纯随机字符才算模糊
    if keywords:
        return False
    # 全是符号/数字/单字母
    if len(stripped) < 2 or stripped.isascii() and len(stripped) < 3:
        return True
    return False


def get_vague_guide(text: str) -> str:
    """模糊输入时的引导提示"""
    return (
        f"'{text}'这个描述我还不太理解 😅\n\n"
        "试试这些简单的描述：\n"
        "• 一个词：梦幻 / 复古 / 温暖 / 空灵 / 失真\n"
        "• 场景感：夜晚、悲伤、浪漫、太空\n"
        "• 随意：随便来一个 / 试试 / 来一个\n"
        "• 英文：warm, dreamy, dark, bright"
    )