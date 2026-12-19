from ultralytics import YOLO

model = YOLO("yolov8n.pt")
model.train(
    data="Model/pool_is/data.yaml",
    epochs=50,
    imgsz=640,
    device="mps",
)