import zipfile
import os
import glob
from io import BytesIO
from flask import Flask, render_template, request, send_file
import pandas as pd
import fitz
from PIL import Image, ImageDraw, ImageFont

app = Flask(__name__)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

def get_available_fonts():
    return [os.path.basename(f) for f in glob.glob(os.path.join(BASE_DIR, "*.ttf"))]

def hex_to_rgb(hex_color):
    hex_color = hex_color.lstrip('#')
    return tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))

def render_text_on_image(img, draw, data_list, coords, config, dpi_scale):
    """Universal function to render text with consistent scaling."""
    for text, field_key in data_list:
        if text and text.lower() != "nan":
            cfg = config[field_key]
            pos = coords[field_key]
            
            # Scale font size based on DPI (150 DPI = 1x, 300 DPI = 2x)
            scaled_size = int(cfg['size'] * dpi_scale)
            font_path = os.path.join(BASE_DIR, cfg['font'])
            
            try:
                f = ImageFont.truetype(font_path, scaled_size)
                # Use anchor="mm" for center alignment
                draw.text((img.width * pos[0], img.height * pos[1]), 
                          text, fill=cfg['color'], font=f, anchor="mm")
            except Exception as e:
                print(f"Font Error: {e}")

@app.route('/')
def start_page():
    return render_template('start.html')

@app.route('/generator')
def generator_page():
    fonts = get_available_fonts()
    return render_template('form.html', fonts=fonts)

@app.route('/preview', methods=['POST'])
def preview_certificate():
    pdf_template = request.files.get('pdf-template')
    
    config = {
        'cert_no': {'font': request.form.get('font-cert'), 'size': int(request.form.get('size-cert', 30)), 'color': hex_to_rgb(request.form.get('color-cert', '#000000'))},
        'name_desig': {'font': request.form.get('font-name'), 'size': int(request.form.get('size-name', 60)), 'color': hex_to_rgb(request.form.get('color-name', '#C1A45B'))},
        'details': {'font': request.form.get('font-details'), 'size': int(request.form.get('size-details', 40)), 'color': hex_to_rgb(request.form.get('color-details', '#000000'))}
    }

    coords = {
        'cert_no': (float(request.form.get('cert_no-x', 0)), float(request.form.get('cert_no-y', 0))),
        'name_desig': (float(request.form.get('name_desig-x', 0)), float(request.form.get('name_desig-y', 0))),
        'details': (float(request.form.get('details-x', 0)), float(request.form.get('details-y', 0)))
    }

    doc = fitz.open(stream=pdf_template.read(), filetype="pdf")
    # Preview DPI = 150
    pix = doc[0].get_pixmap(dpi=150)
    img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
    draw = ImageDraw.Draw(img)

    preview_items = [
        ("C101", 'cert_no'),
        ("Mr. Recipient Name, Designation", 'name_desig'),
        ("IT Dept, College Name, State", 'details')
    ]

    # dpi_scale = 1.0 for 150 DPI
    render_text_on_image(img, draw, preview_items, coords, config, 1.0)

    img_io = BytesIO()
    img.save(img_io, 'PNG')
    img_io.seek(0)
    return send_file(img_io, mimetype='image/png')

@app.route('/upload', methods=['POST'])
def upload_and_generate():
    pdf_template = request.files.get('pdf-template')
    excel_file = request.files.get('excel-names')
    
    config = {
        'cert_no': {'font': request.form.get('font-cert'), 'size': int(request.form.get('size-cert')), 'color': hex_to_rgb(request.form.get('color-cert'))},
        'name_desig': {'font': request.form.get('font-name'), 'size': int(request.form.get('size-name')), 'color': hex_to_rgb(request.form.get('color-name'))},
        'details': {'font': request.form.get('font-details'), 'size': int(request.form.get('size-details')), 'color': hex_to_rgb(request.form.get('color-details'))}
    }

    coords = {
        'cert_no': (float(request.form.get('cert_no-x')), float(request.form.get('cert_no-y'))),
        'name_desig': (float(request.form.get('name_desig-x')), float(request.form.get('name_desig-y'))),
        'details': (float(request.form.get('details-x')), float(request.form.get('details-y')))
    }

    df = pd.read_excel(excel_file)
    template_bytes = pdf_template.read()
    memory_file = BytesIO()

    with zipfile.ZipFile(memory_file, 'w') as zf:
        for _, row in df.iterrows():
            data_row = [str(row.iloc[0]).strip(), str(row.iloc[1]).strip(), str(row.iloc[2]).strip()]
            
            doc = fitz.open(stream=template_bytes, filetype="pdf")
            # Final Result DPI = 300
            pix = doc[0].get_pixmap(dpi=300)
            img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
            draw = ImageDraw.Draw(img)

            items_to_draw = [
                (data_row[0], 'cert_no'),
                (data_row[1], 'name_desig'),
                (data_row[2], 'details')
            ]

            # dpi_scale = 2.0 because 300 DPI is double the 150 DPI preview
            render_text_on_image(img, draw, items_to_draw, coords, config, 2.0)

            pdf_buf = BytesIO()
            img.save(pdf_buf, format="PDF", resolution=300.0)
            zf.writestr(f"{data_row[0]}.pdf", pdf_buf.getvalue())
            doc.close()

    memory_file.seek(0)
    return send_file(memory_file, download_name='certificates.zip', as_attachment=True)

if __name__ == '__main__':
    app.run(debug=True) 