
data = """Station Code,Latitude,Longitude,Station Name
KUR,20.1746,85.6987,Khurda Road Junction
ACTR,20.25,85.75,ACTR Siding
IPCP,20.9409,85.1633,IMFA Siding
JSPK,21.8219,84.0205,JSPL Siding
NINS,20.9333,85.15,Nalco Siding
BSPX,22.2227,85.3524,Banspani
NYG,21.1961,86.8797,Nayagarh
RG,18.7997,83.4246,Rayagada
VSKP,17.7214,83.2904,Visakhapatnam
PRDP,20.2662,86.6669,Paradeep
BBS,20.2647,85.8340,Bhubaneswar
HWH,22.5855,88.3468,Howrah
CSMT,18.9401,72.8347,Mumbai CSMT
NDLS,28.6429,77.2193,New Delhi
MAS,13.0827,80.2707,Chennai Central"""

with open("station_coordinates_PLACEHOLDER.csv", "w", encoding="utf-8") as f:
    f.write(data)

print("station_coordinates_PLACEHOLDER.csv written successfully.")
