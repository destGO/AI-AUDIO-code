import os
import sys
import subprocess
import librosa
import numpy as np
import soundfile as sf
import tempfile
import shutil

# Try to add ffmpeg to path to prevent torchaudio crashing on Windows
FFMPEG_PATH = r"d:\google AI\vocal remover\ffmpeg_shared\ffmpeg-master-latest-win64-gpl-shared\bin"
if os.path.exists(FFMPEG_PATH):
    os.environ["PATH"] = FFMPEG_PATH + os.pathsep + os.environ.get("PATH", "")

NOTE_NAMES = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']

def detect_key(audio_path):
    """
    使用 librosa 偵測音檔原來的 Key
    """
    try:
        # 載入音檔，如果太長只取前 30 秒做為代表，加速運算
        y, sr = librosa.load(audio_path, sr=22050, duration=30.0)
        
        # 分離出和聲部分 (harmonic) 以減少打擊樂器干擾
        y_harmonic, _ = librosa.effects.hpss(y)
        
        # 計算 Chroma CQT (更精確的音階特徵)
        chromagram = librosa.feature.chroma_cqt(y=y_harmonic, sr=sr)
        chroma_mean = np.mean(chromagram, axis=1)
        
        # Krumhansl-Schmuckler profiles (各大調/小調的權重)
        maj_profile = [6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88]
        min_profile = [6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17]
        
        max_corr = -1
        best_key = "未知"
        best_idx = 0
        is_minor = False
        
        for i in range(12):
            shifted_maj = np.roll(maj_profile, i)
            shifted_min = np.roll(min_profile, i)
            
            corr_maj = np.corrcoef(chroma_mean, shifted_maj)[0, 1]
            corr_min = np.corrcoef(chroma_mean, shifted_min)[0, 1]
            
            if corr_maj > max_corr:
                max_corr = corr_maj
                best_key = f"{NOTE_NAMES[i]} Major"
                best_idx = i
                is_minor = False
                
            if corr_min > max_corr:
                max_corr = corr_min
                best_key = f"{NOTE_NAMES[i]} Minor"
                best_idx = i
                is_minor = True
                
        return best_key, best_idx, is_minor
    except Exception as e:
        print(f"Key 偵測錯誤: {e}")
        return "未知", 0, False

def calculate_target_key(original_idx, is_minor, semitones):
    """
    計算升降 Key 後的新 Key
    """
    if original_idx is None:
        return "未知"
    target_idx = int((original_idx + semitones) % 12)
    mode = "Minor" if is_minor else "Major"
    return f"{NOTE_NAMES[target_idx]} {mode}"

def shift_pitch(audio_path, semitones, output_path):
    """
    變更音檔的音高 (Pitch Shifting)，不改變速度
    """
    if semitones == 0:
        # 如果沒有調整，直接複製檔案
        shutil.copy2(audio_path, output_path)
        return output_path
        
    # 支援立體聲 (mono=False)
    y, sr = librosa.load(audio_path, sr=None, mono=False)
    
    if y.ndim > 1:
        # 立體聲處理
        y_shifted = np.array([
            librosa.effects.pitch_shift(y[0], sr=sr, n_steps=semitones),
            librosa.effects.pitch_shift(y[1], sr=sr, n_steps=semitones)
        ])
    else:
        # 單聲道處理
        y_shifted = librosa.effects.pitch_shift(y, sr=sr, n_steps=semitones)
        
    # 將處理後的音訊轉置回正確的形狀 (samples, channels)
    sf.write(output_path, y_shifted.T if y.ndim > 1 else y_shifted, sr)
    return output_path

def remove_vocals(audio_path, output_dir):
    """
    使用 Demucs 來進行一鍵去人聲
    回傳: (伴奏路徑, 人聲路徑)
    """
    os.makedirs(output_dir, exist_ok=True)
    
    model_name = "htdemucs"
    cmd = [
        sys.executable, "-m", "demucs",
        "--name", model_name,
        "--out", output_dir,
        "--float32",  # 使用高品質 float32
        "--two-stems", "vocals", # 只分離為 vocals 和 no_vocals
        audio_path
    ]
    
    # 執行分離
    print(f"開始執行去人聲指令: {' '.join(cmd)}")
    result = subprocess.run(cmd, capture_output=True, text=True)
    
    if result.returncode != 0:
        raise RuntimeError(f"去人聲發生錯誤:\n{result.stderr}")
        
    # Demucs 預設的輸出目錄結構: output_dir/htdemucs/檔案名稱/
    base_name = os.path.splitext(os.path.basename(audio_path))[0]
    out_folder = os.path.join(output_dir, model_name, base_name)
    
    vocals_path = os.path.join(out_folder, "vocals.wav")
    accomp_path = os.path.join(out_folder, "no_vocals.wav")
    
    if not os.path.exists(accomp_path) or not os.path.exists(vocals_path):
        raise FileNotFoundError("找不到 Demucs 輸出的檔案！")
        
    return accomp_path, vocals_path
