from pypdf import PdfReader

try:
    reader = PdfReader("Data Analyst Intern_Assessment_February2026.pdf")
    text = ""
    for page in reader.pages:
        text += page.extract_text() + "\n"
    
    # Simple search for "Submit" context or just print all (it shouldn't be too long for an assessment doc)
    print(text)
except Exception as e:
    print(f"Error reading PDF: {e}")
