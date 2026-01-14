"""
File Preview Service
Handles file previews for images, PDFs, videos, and documents
"""
import os
from flask import render_template, send_file, abort
from utils import get_file_type, safe_load_json
import logging

logger = logging.getLogger('mycloud.preview')

class PreviewService:
    def __init__(self, storage_path, thumbnails_path):
        self.storage_path = storage_path
        self.thumbnails_path = thumbnails_path
    
    def get_preview_data(self, filepath, ownership):
        """Get data needed for file preview"""
        try:
            parts = filepath.split('/')
            if len(parts) == 2:
                date_folder, filename = parts
                full_path = os.path.join(self.storage_path, date_folder, filename)
            else:
                filename = filepath
                full_path = os.path.join(self.storage_path, filepath)
            
            if not os.path.exists(full_path):
                return None
            
            file_type = get_file_type(filename)
            file_size = os.path.getsize(full_path)
            owner = ownership.get(filepath, 'Unknown')
            
            # Check if thumbnail exists
            thumbnail_path = None
            if file_type == 'image':
                thumb_name = f"{filepath.replace('/', '_')}_thumb.jpg"
                thumb_full_path = os.path.join(self.thumbnails_path, thumb_name)
                if os.path.exists(thumb_full_path):
                    thumbnail_path = f"/thumbnails/{thumb_name}"
            
            return {
                'filepath': filepath,
                'filename': filename,
                'file_type': file_type,
                'file_size': file_size,
                'owner': owner,
                'thumbnail': thumbnail_path,
                'preview_url': f"/preview/{filepath}"
            }
        except Exception as e:
            logger.error(f"Error getting preview data: {e}")
            return None
    
    def can_preview(self, filename):
        """Check if file can be previewed"""
        file_type = get_file_type(filename)
        return file_type in ['image', 'video', 'document']
    
    def serve_preview_file(self, filepath):
        """Serve file for preview"""
        try:
            parts = filepath.split('/')
            if len(parts) == 2:
                date_folder, filename = parts
                directory = os.path.join(self.storage_path, date_folder)
            else:
                filename = filepath
                directory = self.storage_path
            
            full_path = os.path.join(directory, filename)
            if not os.path.exists(full_path):
                abort(404)
            
            return send_file(full_path)
        except Exception as e:
            logger.error(f"Error serving preview: {e}")
            abort(500)
