import gradio as gr
import os
from audio_core import detect_key, calculate_target_key, shift_pitch, remove_vocals

# Create output dir
OUTPUT_DIR = "outputs"
os.makedirs(OUTPUT_DIR, exist_ok=True)

def on_audio_upload(audio_path):
    if not audio_path:
        return "尚未上傳", None, False, "請先上傳音檔"
    key_str, idx, is_minor = detect_key(audio_path)
    return key_str, idx, is_minor, key_str

def update_target_key(idx, is_minor, semitones):
    if idx is None:
        return "未知"
    return calculate_target_key(idx, is_minor, semitones)

def process_pitch(audio_path, semitones, progress=gr.Progress()):
    if not audio_path:
        return None, "請先上傳音檔"
    progress(0, desc="開始變更音高...")
    
    filename = os.path.basename(audio_path)
    name, ext = os.path.splitext(filename)
    out_path = os.path.join(OUTPUT_DIR, f"{name}_shifted.wav")
    
    try:
        res_path = shift_pitch(audio_path, semitones, out_path)
        progress(1.0, desc="完成！")
        return res_path, "✅ 升降 Key 處理完成！可於下方試聽與下載。"
    except Exception as e:
        return None, f"❌ 發生錯誤: {e}"

def process_vocals(audio_path, pitched_audio_path, use_pitched, progress=gr.Progress()):
    source_path = pitched_audio_path if use_pitched else audio_path
    
    if not source_path:
        return None, None, "請確認音檔來源是否已準備好！"
        
    progress(0, desc="AI 模型分析與去人聲中，請稍候幾分鐘...")
    try:
        accomp, vocals = remove_vocals(source_path, OUTPUT_DIR)
        progress(1.0, desc="處理完成！")
        return accomp, vocals, "✅ 去人聲完成！"
    except Exception as e:
        return None, None, f"❌ 去人聲錯誤: {e}"

# UI
theme = gr.themes.Soft(primary_hue="indigo", secondary_hue="blue")

with gr.Blocks(theme=theme, title="AI Audio Pro") as demo:
    gr.Markdown("# 🎵 AI 音訊處理大師 (去人聲 & 升降 Key)")
    gr.Markdown("這是一個全新的應用程式，支援自動偵測歌曲調性、升降 Key，以及高品質一鍵去人聲。")
    
    # States
    state_original_idx = gr.State(None)
    state_is_minor = gr.State(False)
    
    with gr.Row():
        with gr.Column(scale=1):
            gr.Markdown("### 1. 上傳音檔")
            input_audio = gr.Audio(label="上傳音樂檔案 (支援 mp3, wav, wma 等)", type="filepath")
            
            with gr.Group():
                gr.Markdown("### 🎹 歌曲調性 (Key)")
                original_key_display = gr.Textbox(label="原曲 Key", interactive=False, value="尚未上傳")
            
            with gr.Group():
                gr.Markdown("### 🎚️ 升降 Key 調整")
                pitch_slider = gr.Slider(minimum=-12, maximum=12, step=1, value=0, label="升降半音數 (0為不調整)")
                target_key_display = gr.Textbox(label="目標 Key", interactive=False, value="尚未上傳")
                btn_pitch = gr.Button("套用升降 Key", variant="primary")
            
            with gr.Group():
                gr.Markdown("### 🎤 去人聲")
                vocal_source = gr.Radio(choices=["使用原檔", "使用升降 Key 後的音檔"], value="使用原檔", label="音訊來源")
                btn_vocals = gr.Button("一鍵去人聲", variant="secondary")
            
            status_text = gr.Textbox(label="系統狀態", interactive=False)
            
        with gr.Column(scale=1):
            gr.Markdown("### 🎧 處理結果與下載 (點擊播放器右上角即可下載檔案)")
            
            gr.Markdown("#### 升降 Key 結果")
            output_pitch = gr.Audio(label="升降 Key 後的音檔", interactive=False)
            
            gr.Markdown("#### 去人聲結果")
            output_accomp = gr.Audio(label="🎸 伴奏 (無人聲)", interactive=False)
            output_vocals = gr.Audio(label="🎤 獨立人聲", interactive=False)

    # Events
    input_audio.change(
        fn=on_audio_upload,
        inputs=[input_audio],
        outputs=[original_key_display, state_original_idx, state_is_minor, target_key_display]
    )
    
    pitch_slider.change(
        fn=update_target_key,
        inputs=[state_original_idx, state_is_minor, pitch_slider],
        outputs=[target_key_display]
    )
    
    btn_pitch.click(
        fn=process_pitch,
        inputs=[input_audio, pitch_slider],
        outputs=[output_pitch, status_text]
    )
    
    # 轉換 radio choice 為 boolean 方便使用
    def map_choice(choice):
        return choice == "使用升降 Key 後的音檔"
        
    use_pitched_state = gr.State(False)
    vocal_source.change(fn=map_choice, inputs=vocal_source, outputs=use_pitched_state)
    
    btn_vocals.click(
        fn=process_vocals,
        inputs=[input_audio, output_pitch, use_pitched_state],
        outputs=[output_accomp, output_vocals, status_text]
    )

if __name__ == "__main__":
    print("啟動 Web UI 中...")
    demo.launch(inbrowser=True)
