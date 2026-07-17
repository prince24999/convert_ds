import re
import json
import random
import pandas as pd
from datasets import load_dataset
from tqdm import tqdm

# ==========================================
# 1. Định nghĩa bộ lọc Regex Tiếng Anh cho 4 tiêu chí
# ==========================================

KEYWORDS_MAP = {
    # Nhóm 1: Hướng dẫn khám (Hospital Navigation & Process Guidance)
    "1_Huong_Dan_Kham": [
        r"\bwhere is\b", r"\bhow to register\b", r"\bhow can i register\b", 
        r"\bprocess\b", r"\bprocedure\b", r"\bguideline\b", r"\bpreparation\b", 
        r"\bcheckup\b", r"\bphysical exam\b", r"\bappointment\b", r"\bbooking\b", 
        r"\bmap\b", r"\bdirection\b", r"\bhow to get to\b", r"\blocation\b"
    ],
    # Nhóm 2: Sàng lọc triệu chứng để phân khoa (Symptom Screening & Specialty Triaging)
    "2_Sang_Loc_Trieu_Chung": [
        r"\bcough\b", r"\bfever\b", r"\bpain\b", r"\bsymptom\b", r"\bache\b", r"\bdizzy\b",
        r"\bvomit\b", r"\bdiarrhea\b", r"\binfection\b", r"\bbreathing\b", r"\bflu\b",
        r"\bwhich clinic\b", r"\bwhich department\b", r"\bspecialist\b", r"\brash\b",
        r"\bswelling\b", r"\bbleeding\b", r"\bthroat\b", r"\bchest\b", r"\bstomach\b"
    ],
    # Nhóm 3: Xoa dịu khách hàng (Patient De-escalation, Reassurance & Empathy)
    "3_Xoa_Diu_Khach_Hang": [
        r"\bworried\b", r"\bscared\b", r"\bafraid\b", r"\bpainful\b", r"\bemergency\b",
        r"\bcomplain\b", r"\bwaiting too long\b", r"\bangry\b", r"\bdisappointed\b",
        r"\bpanic\b", r"\banxious\b", r"\bfrustrated\b", r"\bterrified\b", r"\bdelay\b"
    ],
    # Nhóm 4: Tiếp nhận, thu phí, hóa đơn (Registration, Billing & Invoicing)
    "4_Dang_Ky_Thu_Phi_Hoa_Don": [
        r"\bfee\b", r"\bcost\b", r"\bpayment\b", r"\bbill\b", r"\binvoice\b", 
        r"\binsurance\b", r"\bprice\b", r"\bhow much\b", r"\bcard\b", r"\breceipt\b",
        r"\bco-pay\b", r"\bdeductible\b", r"\brefund\b", r"\bdeposit\b", r"\bcharge\b"
    ]
}

# Các cụm từ LOẠI BỎ (Tránh các câu hỏi học thuật lý thuyết dông dài)
EXCLUDE_KEYWORDS = [
    r"explain the importance", r"provide guidance on", r"describe the", 
    r"what is the difference", r"how does", r"explain how", r"write an essay",
    r"summarize", r"explain in detail", r"provide an overview"
]

def classify_and_filter(user_question):
    user_question_lower = user_question.lower()
    
    # 1. Loại bỏ nếu dính câu hỏi lý thuyết học thuật
    for pattern in EXCLUDE_KEYWORDS:
        if re.search(pattern, user_question_lower):
            return None
            
    # 2. Phân loại vào 1 trong 4 nhóm tiêu chí dựa trên từ khóa tiếng Anh
    for category, patterns in KEYWORDS_MAP.items():
        for pattern in patterns:
            if re.search(pattern, user_question_lower):
                return category  # Khớp nhóm nào trả về nhóm đó ngay
                
    return None

# ==========================================
# 2. Tải Dataset từ Hugging Face
# ==========================================
print("Đang tải dataset 'DR-DRR/Medical_Customer_care' từ Hugging Face...")
# datasets sẽ tự động lưu cache ở local, các lần sau chạy offline 100% cực nhanh
dataset = load_dataset("DR-DRR/Medical_Customer_care", split="train")

print(f"Tải thành công {len(dataset)} dòng dữ liệu thô.")

# Khởi tạo các danh sách phân loại
categorized_data = {
    "1_Huong_Dan_Kham": [],
    "2_Sang_Loc_Trieu_Chung": [],
    "3_Xoa_Diu_Khach_Hang": [],
    "4_Dang_Ky_Thu_Phi_Hoa_Don": []
}

pattern = r"\[INST\](.*?)\[/INST\](.*?)</s>"

# ==========================================
# 3. Tiến hành lọc và phân tách
# ==========================================
print("\nĐang tiến hành lọc và phân loại dữ liệu theo tiêu chí tiếng Anh...")
for row in tqdm(dataset, desc="Filtering & Classifying"):
    row_text = row['text']
    match = re.search(pattern, row_text, re.DOTALL)
    
    if match:
        user_question = match.group(1).strip()
        assistant_response = match.group(2).strip()
        
        category = classify_and_filter(user_question)
        if category:
            categorized_data[category].append({
                "question": user_question,
                "answer": assistant_response
            })

print("\n=== THỐNG KÊ KẾT QUẢ LỌC ===")
for cat, items in categorized_data.items():
    print(f"- Nhóm '{cat}': Lọc được {len(items)} tình huống.")

# ==========================================
# 4. Lấy mẫu ngẫu nhiên (Sampling) và Xuất file
# ==========================================
# Mỗi nhóm lấy ra khoảng 1,000 dòng chất lượng để khách hàng duyệt cho đỡ ngộp
SAMPLES_PER_CATEGORY = 1000
final_review_data = {}

print("\nĐang lấy mẫu ngẫu nhiên cho từng nhóm nghiệp vụ...")
for cat, items in categorized_data.items():
    num_samples = min(SAMPLES_PER_CATEGORY, len(items))
    final_review_data[cat] = random.sample(items, num_samples)

# --- XUẤT EXCEL 4 SHEET CHO KHÁCH HÀNG ---
excel_file = "hoanmy_filtered_for_review.xlsx"
try:
    with pd.ExcelWriter(excel_file, engine='openpyxl') as writer:
        for cat, items in final_review_data.items():
            df = pd.DataFrame(items)
            # Đổi tên cột cho khách hàng dễ nhìn
            df.columns = ["Bệnh nhân hỏi (Patient Inquiry)", "Nhân viên trả lời mẫu (Staff Suggested Response)"]
            df.to_excel(writer, sheet_name=cat, index=False)
    print(f"\n[OK] Đã xuất file Excel cho khách hàng duyệt: '{excel_file}'")
except ImportError:
    print("\n[Lưu ý] Bạn cần cài openpyxl và pandas để xuất Excel: pip install pandas openpyxl")

# --- XUẤT JSON THÔ ĐỂ LẬP TRÌNH ---
json_file = "hoanmy_filtered_raw.json"
with open(json_file, "w", encoding="utf-8") as f:
    json.dump(final_review_data, f, ensure_ascii=False, indent=2)

print(f"[OK] Đã xuất file JSON thô lưu tại local: '{json_file}'")