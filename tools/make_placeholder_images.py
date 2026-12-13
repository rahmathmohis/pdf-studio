"""Dev tool: draw clearly labelled placeholder pictures for the images the reference PDF does not contain.

The real pictures live in the production image folder. Run this once so the other report families can be rendered;
replace the files with the real ones when you have them.
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

IMAGES = Path("assets/Images")
FONT = Path("assets/Fonts/calibrib.ttf")
# name -> (pixel size, background colour); sizes follow the pictures of the same family in the reference
PLACEHOLDERS = {
    "GREEN_avg_epsd_cost.png": ((642, 66), "#A8E6A1"),
    "No_Data_Available_Cost_Band.png": ((1394, 195), "#D9D9D9"),
    "No_Quality_Link_Shared_To_Gain.png": ((1220, 90), "#D9D9D9"),
    "Wellpoint_Logo.jpg": ((312, 99), "#FFFFFF"),
}

for name, (size, color) in PLACEHOLDERS.items():
    target = IMAGES / name
    if target.exists():
        continue
    image = Image.new("RGB", size, color)
    draw = ImageDraw.Draw(image)
    font = ImageFont.truetype(str(FONT), max(12, size[1] // 4))
    draw.text((size[0] // 2, size[1] // 2), f"PLACEHOLDER {Path(name).stem}", fill="#333333", font=font, anchor="mm")
    image.save(target)
    print("made", target)
