FROM reprod-reprod-base:2
# PyMuPDF at the version opencommune pins in uv.lock.
RUN python3 -m pip install --no-cache-dir --break-system-packages pymupdf==1.28.2
COPY pdf_png.py /usr/local/bin/pdf-png
COPY check_rows.py /usr/local/bin/check-rows
RUN chmod +x /usr/local/bin/pdf-png /usr/local/bin/check-rows
