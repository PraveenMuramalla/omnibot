import subprocess
import re
import os
import json
import magic
from datetime import datetime, timedelta
import shutil

def run_rclone_copyid(drive_id, download_dir="./data/drive_google_com", title=None):
    """
    Run rclone copyid commands with the given drive ID:
    1. Check if file was already downloaded in the last week
    2. If not, download the file
    3. Verify file type using magic bytes and correct extension if needed
    4. Create or update metadata.json file
    
    Args:
        drive_id (str): The Google Drive file ID
        download_dir (str): Base directory to save the downloaded file
        
    Returns:
        tuple: (filename, file_size, full_path) if successful, (None, None, None) otherwise
    """
    # Define a mapping of mime types to file extensions
    mime_to_extension = {
        'application/pdf': '.pdf',
        'application/vnd.ms-powerpoint': '.ppt',
        'application/vnd.openxmlformats-officedocument.presentationml.presentation': '.pptx',
        'application/msword': '.doc',
        'application/vnd.openxmlformats-officedocument.wordprocessingml.document': '.docx',
        'application/vnd.ms-excel': '.xls',
        'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet': '.xlsx',
        'text/plain': '.txt',
        'image/jpeg': '.jpg',
        'image/png': '.png',
        'image/gif': '.gif',
        'application/zip': '.zip',
        'video/mp4': '.mp4',
        'audio/mpeg': '.mp3',
        # Add more mappings as needed
    }
    
    try:
        # File directory path
        file_dir = os.path.join(download_dir, drive_id)
        metadata_path = os.path.join(file_dir, "metadata.json")
        
        # Check if metadata file exists and is recent
        if os.path.exists(metadata_path):
            with open(metadata_path, 'r') as f:
                metadata = json.load(f)
            
            # Parse the date from metadata
            last_download_date = datetime.strptime(metadata['date'], "%Y-%m-%d")
            current_date = datetime.now()
            
            # Calculate time difference
            time_difference = current_date - last_download_date
            
            # If file was downloaded less than 7 days ago, skip download
            if time_difference.days < 7:
                print(f"File {metadata['filename']} was already downloaded on {metadata['date']} (within 1 week).")
                print(f"Skipping download. Using existing file.")
                return metadata['filename'], metadata['size'], os.path.join(file_dir, metadata['filename'])
            else:
                print(f"Existing file found but it's older than 1 week ({metadata['date']}). Re-downloading...")
        
        # If we get here, either no metadata exists or it's older than 1 week
        # Create directory if it doesn't exist
        os.makedirs(file_dir, exist_ok=True)
            
        # Construct the dry-run rclone command
        dry_run_command = [
            "rclone", 
            "--dry-run", 
            "backend", 
            "copyid", 
            "google_drive:", 
            drive_id, 
            "test.ext"
        ]
        
        # Run the dry-run command and capture output
        result = subprocess.run(dry_run_command, capture_output=True, text=True, check=True)
        output = result.stderr  # rclone outputs to stderr for notices
        
        # Extract filename and size using regex
        match = re.search(r'NOTICE: (.*?): Skipped copy as --dry-run is set \(size (.*?)\)', output)
        if not match:
            print("Could not extract filename and size from output:")
            print(output)
            return None, None, None
            
        filename = match.group(1)
        file_size = match.group(2)
        
        # Full path for the downloaded file
        full_path = os.path.join(file_dir, filename)
        
        # Construct the actual download command
        download_command = [
            "rclone", 
            "backend", 
            "copyid", 
            "google_drive:", 
            drive_id, 
            full_path
        ]
        
        # Run the download command
        download_result = subprocess.run(download_command, capture_output=True, text=True, check=True)
        print(f"File downloaded successfully to: {full_path}")
        
        # Check file type using magic bytes
        mime_type = magic.Magic(mime=True).from_file(full_path)
        print(f"Detected MIME type: {mime_type}")
        
        # Get current file extension and name parts
        file_root, file_ext = os.path.splitext(filename)
        
        # Check if extension needs correction
        if mime_type in mime_to_extension and file_ext.lower() != mime_to_extension[mime_type]:
            correct_ext = mime_to_extension[mime_type]
            new_filename = file_root + correct_ext
            new_full_path = os.path.join(file_dir, new_filename)
            
            # Rename the file
            shutil.move(full_path, new_full_path)
            print(f"File extension corrected: {filename} -> {new_filename}")
            
            # Update variables for metadata
            filename = new_filename
            full_path = new_full_path
        
        # Create metadata.json file
        metadata = {
            "id": drive_id,
            "view": f"https://drive.google.com/file/d/{drive_id}/view",
            "date": datetime.now().strftime("%Y-%m-%d"),
            "filename": filename,
            "size": file_size,
            "title": title if title is not None else filename
        }
        
        with open(metadata_path, 'w') as f:
            json.dump(metadata, f, indent=4)
        
        print(f"Metadata saved to: {metadata_path}")
        
        return filename, file_size, full_path
            
    except subprocess.CalledProcessError as e:
        print(f"Error running rclone command: {e}")
        print(f"Command output: {e.stderr}")
        return None, None, None
    except Exception as e:
        print(f"Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        return None, None, None

if __name__ == "__main__":
    # Example usage
    drive_id = "14pZPSEwGcjrz2TBdCXn7yDsDcJ6qXj45"  # Replace with your drive ID
    filename, file_size, file_path = run_rclone_copyid(drive_id)
    
    if filename and file_size:
        print(f"Final filename: {filename}")
        print(f"File size: {file_size}")
        print(f"Saved to: {file_path}")