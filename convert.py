import json
import os
import time
from tqdm import tqdm
from pydantic import BaseModel, Field
from typing import List
from google import genai

# ==========================================
# CẤU HÌNH
# ==========================================
INPUT_FILE = "hoanmy_filtered_full.json"
OUTPUT_FILE = "hoanmy_sharegpt_dataset.json"
API_KEY = "AIzaSyDMw6jPp0dH2bagKq3S55-0HDfabhvNZAc"

# Định nghĩa cấu trúc chuẩn cho Gemini output
class DialogueTurn(BaseModel):
    gia_su_nhan_xet: str = Field(description="Nhận xét sửa lỗi, gợi ý từ thay thế, hướng dẫn phát âm chuyên ngành y khoa bằng tiếng Việt trộn tiếng Anh.")
    benh_nhan_dap: str = Field(description="Câu thoại tiếp theo của bệnh nhân.")
    hoc_vien_tra_loi_tiep_theo: str = Field(description="Dự đoán câu trả lời của học viên.")

class MultiTurnDialogue(BaseModel):
    turn_1_gia_su_nhan_xet: str = Field(description="Nhận xét lượt 1.")
    turn_1_benh_nhan_dap: str = Field(description="Câu thoại tiếp theo của bệnh nhân.")
    subsequent_turns: List[DialogueTurn]

# ==========================================
# HÀM XỬ LÝ
# ==========================================
client = genai.Client(api_key=API_KEY)

def generate_sharegpt_record(user_question, assistant_response):
    prompt = f"""
    Bạn là chuyên gia đào tạo Tiếng Anh Y khoa lâm sàng. 
    Phát triển tình huống sau thành kịch bản hội thoại Multi-turn:
    [Tình huống gốc]: {user_question}
    [Học viên trả lời gốc]: {assistant_response}

    Yêu cầu: Gia sư nhận xét tiếng Việt trộn tiếng Anh để sửa từ vựng/phát âm chuẩn y khoa.
    """
    
    response = client.models.generate_content(
        model='gemini-2.0-flash-lite',
        contents=prompt,
        config=genai.types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=MultiTurnDialogue,
            temperature=0.4
        )
    )
    ai_output = json.loads(response.text)
    
    # Định dạng chuẩn ShareGPT
    conversations = [
        {"from": "system", "value": "Bạn là gia sư Tiếng Anh y khoa chuyên nghiệp của bệnh viện Hoàn Mỹ."},
        {"from": "human", "value": f"[Tình huống]: {user_question}\n[Học viên]: {assistant_response}"},
        {"from": "gpt", "value": f"[Gia Sư]: {ai_output['turn_1_gia_su_nhan_xet']}\n[Bệnh Nhân]: {ai_output['turn_1_benh_nhan_dap']}"}
    ]
    
    for turn in ai_output['subsequent_turns']:
        conversations.append({"from": "human", "value": f"[Học viên]: {turn['hoc_vien_tra_loi_tiep_theo']}"})
        conversations.append({"from": "gpt", "value": f"[Gia Sư]: {turn['gia_su_nhan_xet']}\n[Bệnh Nhân]: {turn['benh_nhan_dap']}"})
            
    return {"conversations": conversations}

# ==========================================
# MAIN EXECUTION
# ==========================================
if __name__ == "__main__":
    with open(INPUT_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)

    # Nạp dữ liệu đã xử lý từ trước nếu file output đã tồn tại để resume
    converted_dataset = []
    if os.path.exists(OUTPUT_FILE):
        with open(OUTPUT_FILE, "r", encoding="utf-8") as f:
            converted_dataset = json.load(f)
        print(f"Đã nạp {len(converted_dataset)} mẫu cũ. Đang tiếp tục...")

    # Flatten dữ liệu để xử lý từng mẫu một
    all_items = []
    for cat in data:
        all_items.extend(data[cat])

    for i, item in enumerate(tqdm(all_items[len(converted_dataset):], desc="Cook dữ liệu")):
        try:
            result = generate_sharegpt_record(item['question'], item['answer'])
            if result:
                converted_dataset.append(result)
            
            # Auto-save sau mỗi 50 mẫu
            if (i + 1) % 50 == 0:
                with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
                    json.dump(converted_dataset, f, ensure_ascii=False, indent=2)
                print(f" -> Đã auto-save tới mẫu thứ {len(converted_dataset)}")
                
        except Exception as e:
            print(f"\nLỗi ở mẫu {i}: {e}")
            continue

    # Lưu cuối cùng
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(converted_dataset, f, ensure_ascii=False, indent=2)
    print(f"\nHoàn tất! Tổng cộng {len(converted_dataset)} mẫu chuẩn ShareGPT.")