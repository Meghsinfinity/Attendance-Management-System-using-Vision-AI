import cv2
import face_recognition
import pickle
import datetime
import os
import numpy as np
import requests
import time
import pandas as pd

# ====== OPTIMIZED SETTINGS FOR WINDOWS i5 ======
RESIZE_SCALE = 0.5 # Reduced for better performance
FACE_MATCH_THRESHOLD = 0.6 # Increased threshold for better accuracy
PROCESS_EVERY_N_FRAME = 3# Process every 3rd frame for better performance
MODEL = "hog"  # Use HOG for CPU (faster than CNN)
MIN_FACE_SIZE = 30 # Minimum face size to process
MAX_PROCESSING_TIME =180# 5 minutes maximum processing time
# ==============================================

# API endpoint for marking attendance
API_BASE = "http://localhost:5000"

def load_known_faces():
    """Load known faces from trained model"""
    try:
        with open("trained_model/encodings.pkl", "rb") as f:
            data = pickle.load(f)
        data["encodings"] = np.array(data["encodings"])
        print(f"✅ Loaded {len(data['encodings'])} face encodings for {len(set(data['names']))} people")
        print(f"📋 Known students: {', '.join(sorted(set(data['names'])))}")
        return data
    except Exception as e:
        print(f"❌ Error loading encodings: {e}")
        return {"encodings": [], "names": []}

def mark_attendance_in_system(name, status="Present"):
    """Mark attendance in database via API and ensure CSV is updated"""
    try:
        date_str = datetime.date.today().strftime("%Y-%m-%d")
        time_str = datetime.datetime.now().strftime("%H:%M:%S")
        
        response = requests.post(
            f"{API_BASE}/mark_attendance",
            json={
                'name': name,
                'status': status,
                'date': date_str,
                'time': time_str
            },
            timeout=3
        )
        
        if response.status_code == 200:
            result = response.json()
            if result.get('success'):
                print(f"✅ {name} marked as {status} at {time_str}")
                return True
            else:
                print(f"⚠️  {name}: {result.get('message', 'Unknown error')}")
                return False
        else:
            print(f"❌ Failed to mark {name}: {response.text}")
            return False
    except Exception as e:
        print(f"❌ API Error for {name}: {e}")
        return False

def update_csv_directly(name, status="Present"):
    """Directly update CSV file to ensure all statuses are stored"""
    try:
        date_str = datetime.date.today().strftime("%Y-%m-%d")
        time_str = datetime.datetime.now().strftime("%H:%M:%S")
        csv_path = f"attendance/{date_str}.csv"
        
        # Read existing CSV or create new one
        if os.path.exists(csv_path):
            df = pd.read_csv(csv_path)
        else:
            df = pd.DataFrame(columns=['Name', 'Time', 'Status', 'Date'])
        
        # Update or add record
        mask = (df['Name'] == name) & (df['Date'] == date_str)
        if mask.any():
            # Update existing record - only if new status is Present or current status is not Present
            current_status = df.loc[mask, 'Status'].iloc[0]
            if status == 'Present' or current_status != 'Present':
                df.loc[mask, 'Time'] = time_str
                df.loc[mask, 'Status'] = status
                print(f"📝 CSV Updated: {name} -> {status}")
        else:
            # Add new record
            new_record = pd.DataFrame({
                'Name': [name],
                'Time': [time_str],
                'Status': [status],
                'Date': [date_str]
            })
            df = pd.concat([df, new_record], ignore_index=True)
            print(f"📝 CSV Added: {name} -> {status}")
        
        # Write back to CSV
        df.to_csv(csv_path, index=False)
        return True
        
    except Exception as e:
        print(f"❌ Error updating CSV for {name}: {e}")
        return False

def save_unknown_face(frame, box):
    """Save unknown face for later review"""
    try:
        top, right, bottom, left = [int(c/RESIZE_SCALE) for c in box]
        
        # Ensure coordinates are within frame bounds
        top = max(0, top)
        left = max(0, left)
        bottom = min(frame.shape[0], bottom)
        right = min(frame.shape[1], right)
        
        # Check if face region is valid
        if bottom - top > MIN_FACE_SIZE and right - left > MIN_FACE_SIZE:
            face_img = frame[top:bottom, left:right]
            
            if face_img.size > 0:
                timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S_%f")
                filename = f"unknown/unknown_{timestamp}.jpg"
                cv2.imwrite(filename, face_img)
                print(f"📸 Unknown face saved: {filename}")
    except Exception as e:
        print(f"❌ Error saving unknown face: {e}")

def mark_all_remaining_absent():
    """Mark all students as absent who weren't detected during processing"""
    try:
        date_str = datetime.date.today().strftime("%Y-%m-%d")
        response = requests.post(
            f"{API_BASE}/mark_all_remaining_absent",
            json={'date': date_str},
            timeout=5
        )
        
        if response.status_code == 200:
            result = response.json()
            if result.get('success'):
                print(f"✅ {result['message']}")
                return True
            else:
                print(f"⚠️  {result.get('message', 'Unknown error')}")
                return False
        else:
            print(f"❌ Failed to mark remaining students as absent: {response.text}")
            return False
    except Exception as e:
        print(f"❌ API Error marking remaining absent: {e}")
        return False

def get_known_students():
    """Get list of all known students from the system"""
    try:
        response = requests.get(f"{API_BASE}/get_known_students", timeout=5)
        if response.status_code == 200:
            students = response.json()
            print(f"📋 System has {len(students)} registered students")
            return students
        else:
            print(f"❌ Failed to get student list: {response.text}")
            return []
    except Exception as e:
        print(f"❌ API Error getting students: {e}")
        return []

def process_video(video_source, processing_mode="auto"):
    """
    Process video for face recognition
    processing_mode: "auto" (stops after all detected) or "manual" (runs until 'q' pressed)
    """
    # Load known faces
    data = load_known_faces()
    if len(data["encodings"]) == 0:
        print("❌ No face encodings found. Please train the model first.")
        return

    # Get list of all students from system
    all_students = get_known_students()
    
    # Setup folders
    os.makedirs("attendance", exist_ok=True)
    os.makedirs("unknown", exist_ok=True)

    # Track already processed faces to avoid duplicates
    processed_faces_today = set()
    last_processed_time = {}
    cooldown_period = 30  # seconds
    
    cap = cv2.VideoCapture(video_source)
    if not cap.isOpened():
        print("❌ Error: Video source not accessible")
        return

    # Set optimal window size
    window_name = "Live Attendance - Press Q to Quit"
    cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(window_name, 1000, 700)

    # Get video properties for better performance
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    cap.set(cv2.CAP_PROP_FPS, 15)
    
    print(f"🚀 Processing started | Date: {datetime.date.today()}")
    print(f"📋 Mode: {processing_mode}")
    if processing_mode == "auto":
        print("⏰ Auto-stop enabled: Will stop after 5 minutes or when no new faces detected")
    print("🔴 Press Q to quit manually")
    print("🔵 Press A to stop and mark remaining as absent")
    
    frame_count = 0
    fps_counter = 0
    start_time = time.time()
    processing_start_time = time.time()
    today_str = datetime.date.today().strftime("%Y-%m-%d")
    
    # For auto mode - track when we last detected a new face
    last_new_face_time = time.time()
    no_new_faces_timeout = 30  # Stop if no new faces for 30 seconds
    
    while True:
        ret, frame = cap.read()
        if not ret: 
            print("🎬 Video ended or frame not available")
            break
        
        frame_count += 1
        fps_counter += 1
        
        # Calculate FPS every second
        current_time = time.time()
        if current_time - start_time >= 1.0:
            fps = fps_counter
            fps_counter = 0
            start_time = current_time
        
        # Skip frames for better performance
        if frame_count % PROCESS_EVERY_N_FRAME != 0: 
            continue
        
        # Face detection
        small_frame = cv2.resize(frame, (0, 0), fx=RESIZE_SCALE, fy=RESIZE_SCALE)
        rgb_small = cv2.cvtColor(small_frame, cv2.COLOR_BGR2RGB)
        
        # Detect faces with more sensitive settings
        boxes = face_recognition.face_locations(rgb_small, model=MODEL, number_of_times_to_upsample=1)
        encodings = face_recognition.face_encodings(rgb_small, boxes)

        new_faces_detected = False
        faces_in_frame = 0

        for encoding, box in zip(encodings, boxes):
            faces_in_frame += 1
            if len(data["encodings"]) > 0:
                distances = face_recognition.face_distance(data["encodings"], encoding)
                best_idx = np.argmin(distances) if len(distances) > 0 else None
                
                name = "Unknown"
                confidence = 0.0
                
                if best_idx is not None:
                    confidence = 1 - distances[best_idx]
                    if confidence > FACE_MATCH_THRESHOLD:
                        name = data["names"][best_idx]
                
                # Create unique identifier for this face session
                face_id = f"{name}_{hash(tuple(encoding)) % 10000}"
                current_time = time.time()
                
                # Check if we should process this face
                should_process = False
                if name == "Unknown":
                    # Process unknown faces with cooldown
                    if face_id not in last_processed_time or current_time - last_processed_time[face_id] > cooldown_period:
                        should_process = True
                        new_faces_detected = True
                else:
                    # For known faces, check if already processed today
                    today_face_id = f"{today_str}_{name}"
                    if today_face_id not in processed_faces_today:
                        should_process = True
                        new_faces_detected = True
                
                # Process attendance if needed
                if should_process:
                    if name != "Unknown":
                        # Mark known face as present using API
                        api_success = mark_attendance_in_system(name, "Present")
                        # Also update CSV directly as backup
                        csv_success = update_csv_directly(name, "Present")
                        if api_success or csv_success:
                            processed_faces_today.add(today_face_id)
                            last_processed_time[face_id] = current_time
                            last_new_face_time = current_time
                    else:
                        # Mark unknown face and save image
                        api_success = mark_attendance_in_system("Unknown", "Unknown")
                        # Also update CSV directly as backup
                        csv_success = update_csv_directly("Unknown", "Unknown")
                        if api_success or csv_success:
                            save_unknown_face(frame, box)
                            last_processed_time[face_id] = current_time
                            last_new_face_time = current_time
            
            # Draw bounding box and label with better visibility
            top, right, bottom, left = [int(c/RESIZE_SCALE) for c in box]
            color = (0, 255, 0) if name != "Unknown" else (0, 0, 255)
            
            # Draw thicker rectangle
            cv2.rectangle(frame, (left, top), (right, bottom), color, 3)
            
            # Draw filled background for text
            label = f"{name} ({confidence:.2f})" if name != "Unknown" else "Unknown"
            text_size = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.7, 2)[0]
            cv2.rectangle(frame, (left, top - text_size[1] - 10), (left + text_size[0], top), color, -1)
            
            # Put text with better visibility
            cv2.putText(frame, label, (left, top - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)

        # Display frame info with better formatting
        info_y = 30
        info_spacing = 25
        
        cv2.putText(frame, f"Frame: {frame_count}", (10, info_y), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        cv2.putText(frame, f"Faces Detected: {faces_in_frame}", (10, info_y + info_spacing), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        cv2.putText(frame, f"Date: {today_str}", (10, info_y + info_spacing * 2), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        cv2.putText(frame, f"Marked Today: {len(processed_faces_today)}", (10, info_y + info_spacing * 3), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        
        # Show mode and stop conditions
        if processing_mode == "auto":
            elapsed_time = current_time - processing_start_time
            remaining_time = MAX_PROCESSING_TIME - elapsed_time
            cv2.putText(frame, f"Auto Mode - Time left: {int(remaining_time)}s", (10, info_y + info_spacing * 4), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
            
            # Show auto-stop status
            time_since_last_face = current_time - last_new_face_time
            cv2.putText(frame, f"No face timeout: {int(no_new_faces_timeout - time_since_last_face)}s", 
                       (10, info_y + info_spacing * 5), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        else:
            cv2.putText(frame, "Manual Mode - Press Q to quit", (10, info_y + info_spacing * 4), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)

        cv2.imshow(window_name, frame)
        
        # Check for quit key
        key = cv2.waitKey(1) & 0xFF
        if key == ord('q'):
            print("⏹️  Manual stop requested by user")
            break
        elif key == ord('a'):  # Press 'a' to manually mark all remaining as absent
            print("📋 Manually marking all remaining students as absent...")
            if mark_all_remaining_absent():
                print("✅ Successfully marked all remaining as absent")
            break
            
        # Auto-stop conditions
        if processing_mode == "auto":
            current_time = time.time()
            elapsed_time = current_time - processing_start_time
            
            # Stop if maximum time reached
            if elapsed_time >= MAX_PROCESSING_TIME:
                print(f"⏰ Maximum processing time ({MAX_PROCESSING_TIME}s) reached")
                break
                
            # Stop if no new faces detected for timeout period
            if faces_in_frame == 0 and (current_time - last_new_face_time) >= no_new_faces_timeout:
                print(f"⏰ No faces detected for {no_new_faces_timeout}s - stopping")
                break

    cap.release()
    cv2.destroyAllWindows()
    
    # Final report and mark remaining as absent
    print(f"\n🎉 Face recognition processing completed!")
    print(f"📊 Total frames processed: {frame_count}")
    print(f"👤 Total unique faces marked today: {len(processed_faces_today)}")
    print(f"⏱️  Total processing time: {time.time() - processing_start_time:.1f} seconds")
    
    # Mark all remaining students as absent
    print(f"\n📋 Marking all remaining students as absent...")
    if mark_all_remaining_absent():
        print("✅ Successfully completed attendance marking for today!")
    else:
        print("❌ Failed to mark remaining students as absent")

def main():
    print("\n" + "="*50)
    print("🎯 AUTOMATED ATTENDANCE MANAGEMENT SYSTEM USING AI")
    print("="*50)
    
    # Check if encodings exist
    if not os.path.exists("trained_model/encodings.pkl"):
        print("❌ No trained model found. Please run encode_faces.py first.")
        exit(1)
    
    # Create necessary directories
    os.makedirs("trained_model", exist_ok=True)
    os.makedirs("attendance", exist_ok=True)
    os.makedirs("unknown", exist_ok=True)
    
    choice = input("1. Webcam\n2. Video File\nSelect source (1/2): ").strip()
    
    mode_choice = input("Select mode:\n1. Auto (stops automatically + marks remaining absent)\n2. Manual (press Q to stop)\nChoose (1/2): ").strip()
    processing_mode = "auto" if mode_choice == "1" else "manual"
    
    if choice == "1":
        print("📹 Starting webcam...")
        print("💡 Make sure you have proper lighting and face the camera directly")
        print("💡 Press 'A' to manually stop and mark all remaining as absent")
        process_video(0, processing_mode)
    elif choice == "2":
        video_path = input("Enter video path: ").strip('"\'')
        if os.path.exists(video_path):
            print(f"🎥 Processing video: {video_path}")
            process_video(video_path, processing_mode)
        else:
            print("❌ Error: File not found")
    else:
        print("❌ Invalid choice")

if __name__ == "__main__":
    main()