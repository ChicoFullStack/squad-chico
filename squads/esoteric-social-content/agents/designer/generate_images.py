import sys
import yaml
import re
import os
from PIL import Image, ImageDraw, ImageFont

def get_font(size):
    try:
        # Try a common sans-serif font on Windows
        return ImageFont.truetype("segoeui.ttf", size)
    except:
        return ImageFont.load_default()

def wrap_text(text, font, max_width):
    lines = []
    # If the text has explicit newlines, split them first
    paragraphs = text.split('\n')
    
    for p in paragraphs:
        if not p.strip():
            lines.append("")
            continue
        words = p.split(' ')
        current_line = []
        for word in words:
            current_line.append(word)
            # Check width
            # pillow >= 10 uses textbbox
            left, top, right, bottom = font.getbbox(' '.join(current_line))
            width = right - left
            if width > max_width:
                current_line.pop()
                lines.append(' '.join(current_line))
                current_line = [word]
        if current_line:
            lines.append(' '.join(current_line))
    return lines

def generate_carousel(md_file_path, output_dir):
    with open(md_file_path, 'r', encoding='utf-8') as f:
        content = f.read()

    # Extract YAML block
    yaml_match = re.search(r'`yaml(.*?)`', content, re.DOTALL)
    if not yaml_match:
        print("YAML não encontrado.")
        sys.exit(1)
        
    data = yaml.safe_load(yaml_match.group(1))
    slides = data.get('instagram_feed', {}).get('slides', [])
    
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)

    font_size = 60
    font = get_font(font_size)
    bg_color = (250, 246, 240)  # Light cream/parchment
    text_color = (40, 40, 45)   # Dark gray/charcoal
    border_color = (190, 150, 80) # Gold/Bronze
    
    
    img_paths = []
    
    for slide in slides:
        num = slide.get('numero', 1)
        texto = slide.get('texto_imagem', '')
        
        # Create 1080x1350 image
        img = Image.new('RGB', (1080, 1350), color=bg_color)
        draw = ImageDraw.Draw(img)
        
        # Wrap text
        max_w = 1080 - 160
        lines = wrap_text(texto, font, max_w)
        
        # Calculate total height
        line_height = font.getbbox("Hg")[3] - font.getbbox("Hg")[1] + 20
        total_h = len(lines) * line_height
        
        y_text = (1350 - total_h) / 2
        
        for line in lines:
            if line:
                # Calculate width to center
                left, top, right, bottom = font.getbbox(line)
                line_w = right - left
                x_text = (1080 - line_w) / 2
                draw.text((x_text, y_text), line, font=font, fill=text_color)
            y_text += line_height
            
        # Draw a simple border
        draw.rectangle([40, 40, 1040, 1310], outline=border_color, width=6)
        
        out_path = os.path.join(output_dir, f"slide_{num:02d}.jpg")
        img.save(out_path, quality=90)
        img_paths.append(out_path)
        print(f"Gerado {out_path}")

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Uso: python generate_images.py <input.md> <output_dir>")
        sys.exit(1)
    
    generate_carousel(sys.argv[1], sys.argv[2])
