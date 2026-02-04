from pypdf import PdfReader
import re

reader = PdfReader("Data Analyst Intern_Assessment_February2026.pdf")
text = ""
for page in reader.pages:
    text += page.extract_text() + "\n"

# Search for common submission patterns
keywords = ["submit", "submission", "email", "@", "upload", "link", "form"]
print("--- Search Results ---")
for line in text.split('\n'):
    line_lower = line.lower()
    if any(k in line_lower for k in keywords):
        print(line)

print("\n--- First Page Content ---")
print(reader.pages[0].extract_text())
