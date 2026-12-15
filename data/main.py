from PIL import Image, ImageDraw
import sqlite3
import random



# SETUP SCALES
schematic_path = "plan2_lowres.png"
#a1 height * schematic scale   - convert to m
schematic_height_m = (594*100)/1000

with Image.open(schematic_path) as image:
    schematic_height_px, schamatic_width_pixel = image.size

m_px_scale = schematic_height_px/schematic_height_m

point_radius = round(schematic_height_px/200)


print(schematic_height_m)
print(schematic_height_px)
print(m_px_scale)


def m_to_px(m):
    return round(m*m_px_scale)


def dict_factory(cursor, row):
    d = {}
    for idx, col in enumerate(cursor.description):
        d[col[0]] = row[idx]
    return d





def main():
    db = sqlite3.connect("sqlite.db")
    db.row_factory = dict_factory

    nodes = db.execute("SELECT * FROM nodes").fetchall()
    image = Image.open(schematic_path)
    draw = ImageDraw.Draw(image)

    for node in nodes:
        node_x = m_to_px(node["coord_x"])
        node_y = m_to_px(node["coord_y"])

        draw.circle((node_x, node_y), point_radius, fill="red")
        print(node_x, node_y)

    image.save("plotted.png")

    





def line(image_path, output_path):
    image = Image.open(image_path)
    draw = ImageDraw.Draw(image)
    colors = ["red", "green", "blue", "yellow",
              "purple", "orange"]
    for i in range(0, 100, 20):
        draw.line((i, 0) + image.size, width=5, 
                  fill=random.choice(colors))
    image.save(output_path)


if __name__ == "__main__":
    main()





