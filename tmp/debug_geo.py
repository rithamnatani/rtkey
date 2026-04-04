from rtkey.geometry import get_geometry

geo = get_geometry("wadf_wide_angle_v1")
for i, row in enumerate(geo.rows):
    print(f"Row {i} has {len(row)} tokens: {row}")
