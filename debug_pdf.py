import pdfplumber

with open('сайт zameny2022-2023dist.pdf', 'rb') as f:
    pdf = pdfplumber.open(f)
    
    for page_num, page in enumerate(pdf.pages):
        text = page.extract_text() or ''
        tables = page.extract_tables()
        for table in tables:
            for row in table:
                if row:
                    row_str = str(row)
                    if 'Королева' in row_str:
                        print(f'Page {page_num + 1}: {row}')
