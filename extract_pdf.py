
import pdfplumber

def extract_text(pdf_path):
    try:
        with pdfplumber.open(pdf_path) as pdf:
            text = ""
            for page in pdf.pages:
                text += page.extract_text() + "\n"
            return text
    except Exception as e:
        return str(e)

if __name__ == "__main__":
    pdf_path = "FOIS_Project_Requirements.pdf"
    with open("requirements_extracted.txt", "w", encoding="utf-8") as f:
        f.write(extract_text(pdf_path))
    print("Extraction complete. Check requirements_extracted.txt")
