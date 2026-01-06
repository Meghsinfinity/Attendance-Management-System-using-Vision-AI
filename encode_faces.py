import os
import face_recognition
import pickle
import cv2

dataset_dir = 'dataset'
encoding_file = 'trained_model/encodings.pkl'

# Create trained_model directory if it doesn't exist
os.makedirs(os.path.dirname(encoding_file), exist_ok=True)

known_encodings = []
known_names = []

print("[INFO] Starting training...")
print("[INFO] Scanning folder:", dataset_dir)

# Clear existing encodings
if os.path.exists(encoding_file):
    os.remove(encoding_file)
    print("[INFO] Cleared existing encodings")

# List all folders in dataset
folders = os.listdir(dataset_dir)
print(f"[INFO] Found {len(folders)} folders in dataset:")
for folder in sorted(folders):
    print(f"  📁 {folder}")

for person_name in os.listdir(dataset_dir):
    person_path = os.path.join(dataset_dir, person_name)
    print(f"\n➡ Processing: {person_name}")

    if not os.path.isdir(person_path):
        print(f"   ⚠ Skipping (not a folder): {person_name}")
        continue

    image_files = [f for f in os.listdir(person_path) if f.lower().endswith(('.png', '.jpg', '.jpeg'))]
    print(f"   📷 Found {len(image_files)} images")

    if len(image_files) == 0:
        print(f"   ⚠ No images found in {person_name}")
        continue

    for img_name in image_files:
        img_path = os.path.join(person_path, img_name)
        print(f"    Processing: {img_name}")

        try:
            # Load image
            image = face_recognition.load_image_file(img_path)
            
            # Detect faces
            boxes = face_recognition.face_locations(image, model='hog')
            
            if len(boxes) == 0:
                print(f"    ⚠ No faces found in {img_name}")
                continue
                
            encodings = face_recognition.face_encodings(image, boxes)

            print(f"    ✅ Found {len(encodings)} faces in {img_name}")

            for encoding in encodings:
                known_encodings.append(encoding)
                known_names.append(person_name)
                
        except Exception as e:
            print(f"    ❌ Error processing {img_name}: {str(e)}")

if not known_encodings:
    print("[ERROR] No encodings were found. Make sure images have clear faces.")
    print("[INFO] Check that:")
    print("   - The dataset folder contains subfolders named after each person")
    print("   - Each subfolder contains clear face images of that person")
    print("   - Images are in supported formats (jpg, png, etc.)")
    exit(1)

# Save encodings
data = {"encodings": known_encodings, "names": known_names}

with open(encoding_file, "wb") as f:
    pickle.dump(data, f)

print(f"\n[SUCCESS] Encoding completed!")
print(f"   - Total encodings: {len(known_encodings)}")
print(f"   - Unique people: {len(set(known_names))}")
print(f"   - People trained: {', '.join(sorted(set(known_names)))}")
print(f"   - Saved to: {encoding_file}")