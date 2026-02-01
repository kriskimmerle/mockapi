#!/usr/bin/env python3
"""
mockapi - Instant mock REST API from JSON files
A Python equivalent of json-server with zero dependencies
"""

import argparse
import json
import os
import sys
import time
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple
import re
import copy

__version__ = "1.0.0"

class Database:
    """Thread-safe in-memory database backed by JSON file"""
    
    def __init__(self, filepath: str):
        self.filepath = filepath
        self.lock = threading.Lock()
        self.data: Dict[str, List[Dict]] = {}
        self.original_data: Dict[str, List[Dict]] = {}
        self.load()
    
    def load(self):
        """Load data from JSON file"""
        try:
            with open(self.filepath, 'r') as f:
                self.data = json.load(f)
                self.original_data = copy.deepcopy(self.data)
        except FileNotFoundError:
            print(f"Error: File '{self.filepath}' not found", file=sys.stderr)
            sys.exit(1)
        except json.JSONDecodeError as e:
            print(f"Error: Invalid JSON in '{self.filepath}': {e}", file=sys.stderr)
            sys.exit(1)
    
    def save(self):
        """Save data back to JSON file"""
        with self.lock:
            try:
                with open(self.filepath, 'w') as f:
                    json.dump(self.data, f, indent=2)
            except Exception as e:
                print(f"Error saving to file: {e}", file=sys.stderr)
    
    def get_collection(self, name: str) -> Optional[List[Dict]]:
        """Get a collection by name"""
        with self.lock:
            return self.data.get(name)
    
    def get_item(self, collection: str, item_id: Any) -> Optional[Dict]:
        """Get a single item from collection by id"""
        with self.lock:
            items = self.data.get(collection, [])
            for item in items:
                if str(item.get('id')) == str(item_id):
                    return item
        return None
    
    def add_item(self, collection: str, item: Dict) -> Dict:
        """Add item to collection with auto-increment id"""
        with self.lock:
            if collection not in self.data:
                return None
            
            items = self.data[collection]
            # Auto-increment id
            if 'id' not in item:
                max_id = max([i.get('id', 0) for i in items], default=0)
                item['id'] = max_id + 1
            
            items.append(item)
            return item
    
    def update_item(self, collection: str, item_id: Any, item: Dict, partial: bool = False) -> Optional[Dict]:
        """Update an item (PUT for full replace, PATCH for partial)"""
        with self.lock:
            items = self.data.get(collection, [])
            for i, existing in enumerate(items):
                if str(existing.get('id')) == str(item_id):
                    if partial:
                        # PATCH: merge with existing
                        items[i] = {**existing, **item}
                        items[i]['id'] = existing['id']  # Preserve id
                    else:
                        # PUT: full replace
                        item['id'] = existing['id']  # Preserve id
                        items[i] = item
                    return items[i]
        return None
    
    def delete_item(self, collection: str, item_id: Any) -> bool:
        """Delete an item from collection"""
        with self.lock:
            items = self.data.get(collection, [])
            for i, item in enumerate(items):
                if str(item.get('id')) == str(item_id):
                    items.pop(i)
                    return True
        return False
    
    def reset(self):
        """Reset database to original state"""
        with self.lock:
            self.data = copy.deepcopy(self.original_data)
    
    def snapshot(self) -> Dict:
        """Get current database state"""
        with self.lock:
            return copy.deepcopy(self.data)


class MockAPIHandler(BaseHTTPRequestHandler):
    """HTTP request handler for mock API"""
    
    db: Database = None
    config: Dict = {}
    
    def log_message(self, format, *args):
        """Override to control logging"""
        if not self.config.get('quiet', False):
            super().log_message(format, *args)
    
    def add_cors_headers(self):
        """Add CORS headers if enabled"""
        if not self.config.get('no_cors', False):
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Access-Control-Allow-Methods', 'GET, POST, PUT, PATCH, DELETE, OPTIONS')
            self.send_header('Access-Control-Allow-Headers', 'Content-Type')
    
    def apply_delay(self):
        """Apply artificial delay if configured"""
        delay = self.config.get('delay', 0)
        if delay > 0:
            time.sleep(delay / 1000.0)
    
    def send_json_response(self, data: Any, status: int = 200, headers: Dict = None):
        """Send JSON response"""
        self.apply_delay()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.add_cors_headers()
        
        if headers:
            for key, value in headers.items():
                self.send_header(key, value)
        
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())
    
    def parse_path(self) -> Tuple[str, Optional[str], Optional[str], Dict]:
        """Parse URL path into components"""
        parsed = urlparse(self.path)
        path_parts = [p for p in parsed.path.split('/') if p]
        query_params = parse_qs(parsed.query)
        
        # Flatten query params (take first value)
        params = {k: v[0] if len(v) == 1 else v for k, v in query_params.items()}
        
        collection = path_parts[0] if len(path_parts) > 0 else None
        item_id = path_parts[1] if len(path_parts) > 1 else None
        nested = path_parts[2] if len(path_parts) > 2 else None
        
        return collection, item_id, nested, params
    
    def filter_items(self, items: List[Dict], params: Dict) -> List[Dict]:
        """Apply filtering based on query params"""
        result = items.copy()
        
        # Full-text search
        if 'q' in params:
            q = params['q'].lower()
            result = [
                item for item in result
                if any(q in str(v).lower() for v in item.values())
            ]
        
        # Field filters
        for key, value in params.items():
            if key.startswith('_') or key == 'q':
                continue
            result = [
                item for item in result
                if str(item.get(key, '')).lower() == value.lower()
            ]
        
        return result
    
    def sort_items(self, items: List[Dict], params: Dict) -> List[Dict]:
        """Apply sorting"""
        if '_sort' in params:
            sort_field = params['_sort']
            reverse = params.get('_order', 'asc').lower() == 'desc'
            
            try:
                return sorted(
                    items,
                    key=lambda x: x.get(sort_field, ''),
                    reverse=reverse
                )
            except Exception:
                return items
        
        return items
    
    def paginate_items(self, items: List[Dict], params: Dict) -> Tuple[List[Dict], Dict]:
        """Apply pagination and return Link headers"""
        headers = {}
        
        if '_page' in params and '_limit' in params:
            try:
                page = int(params['_page'])
                limit = int(params['_limit'])
                
                total = len(items)
                start = (page - 1) * limit
                end = start + limit
                
                # Build Link header
                base_url = self.path.split('?')[0]
                links = []
                
                if page > 1:
                    links.append(f'<{base_url}?_page=1&_limit={limit}>; rel="first"')
                    links.append(f'<{base_url}?_page={page-1}&_limit={limit}>; rel="prev"')
                
                if end < total:
                    links.append(f'<{base_url}?_page={page+1}&_limit={limit}>; rel="next"')
                    last_page = (total + limit - 1) // limit
                    links.append(f'<{base_url}?_page={last_page}&_limit={limit}>; rel="last"')
                
                if links:
                    headers['Link'] = ', '.join(links)
                headers['X-Total-Count'] = str(total)
                
                return items[start:end], headers
            except ValueError:
                pass
        
        return items, headers
    
    def get_nested_items(self, parent_collection: str, parent_id: str, nested_collection: str) -> Optional[List[Dict]]:
        """Get nested resources (e.g., /users/1/posts)"""
        parent_item = self.db.get_item(parent_collection, parent_id)
        if not parent_item:
            return None
        
        nested_items = self.db.get_collection(nested_collection)
        if nested_items is None:
            return None
        
        # Find foreign key field (e.g., userId for users)
        fk_field = parent_collection.rstrip('s') + 'Id'
        if parent_collection.endswith('ies'):
            fk_field = parent_collection[:-3] + 'yId'
        
        # Filter by foreign key
        result = [
            item for item in nested_items
            if str(item.get(fk_field)) == str(parent_id)
        ]
        
        return result
    
    def serve_static(self, path: str):
        """Serve static files"""
        static_dir = self.config.get('static')
        if not static_dir:
            self.send_error(404)
            return
        
        # Security: prevent directory traversal
        requested_path = os.path.normpath(path.lstrip('/'))
        file_path = os.path.join(static_dir, requested_path)
        
        if not os.path.abspath(file_path).startswith(os.path.abspath(static_dir)):
            self.send_error(403)
            return
        
        if os.path.isfile(file_path):
            self.send_response(200)
            
            # Guess content type
            if file_path.endswith('.html'):
                content_type = 'text/html'
            elif file_path.endswith('.css'):
                content_type = 'text/css'
            elif file_path.endswith('.js'):
                content_type = 'application/javascript'
            elif file_path.endswith('.json'):
                content_type = 'application/json'
            else:
                content_type = 'application/octet-stream'
            
            self.send_header('Content-Type', content_type)
            self.add_cors_headers()
            self.end_headers()
            
            with open(file_path, 'rb') as f:
                self.wfile.write(f.read())
        else:
            self.send_error(404)
    
    def do_OPTIONS(self):
        """Handle OPTIONS for CORS preflight"""
        self.send_response(200)
        self.add_cors_headers()
        self.end_headers()
    
    def do_GET(self):
        """Handle GET requests"""
        collection, item_id, nested, params = self.parse_path()
        
        # Special endpoints
        if collection == '__snapshot':
            snapshot = self.db.snapshot()
            self.send_json_response(snapshot)
            return
        
        # Static file serving
        if self.config.get('static') and not self.db.get_collection(collection):
            self.serve_static(self.path)
            return
        
        # Collection not found
        if not collection or self.db.get_collection(collection) is None:
            self.send_error(404, f"Collection '{collection}' not found")
            return
        
        # Nested resources
        if item_id and nested:
            items = self.get_nested_items(collection, item_id, nested)
            if items is None:
                self.send_error(404)
                return
            
            items = self.filter_items(items, params)
            items = self.sort_items(items, params)
            items, headers = self.paginate_items(items, params)
            
            self.send_json_response(items, headers=headers)
            return
        
        # Single item
        if item_id:
            item = self.db.get_item(collection, item_id)
            if item:
                self.send_json_response(item)
            else:
                self.send_error(404, f"Item with id '{item_id}' not found")
            return
        
        # Collection list
        items = self.db.get_collection(collection)
        items = self.filter_items(items, params)
        items = self.sort_items(items, params)
        items, headers = self.paginate_items(items, params)
        
        self.send_json_response(items, headers=headers)
    
    def do_POST(self):
        """Handle POST requests"""
        if self.config.get('read_only', False):
            self.send_error(403, "Server is in read-only mode")
            return
        
        collection, _, _, _ = self.parse_path()
        
        # Special endpoints
        if collection == '__reset':
            self.db.reset()
            self.db.save()
            self.send_json_response({"message": "Database reset to original state"})
            return
        
        if not collection or self.db.get_collection(collection) is None:
            self.send_error(404, f"Collection '{collection}' not found")
            return
        
        # Parse request body
        content_length = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(content_length).decode()
        
        try:
            item = json.loads(body)
        except json.JSONDecodeError:
            self.send_error(400, "Invalid JSON")
            return
        
        new_item = self.db.add_item(collection, item)
        self.db.save()
        
        self.send_json_response(new_item, status=201)
    
    def do_PUT(self):
        """Handle PUT requests (full replace)"""
        if self.config.get('read_only', False):
            self.send_error(403, "Server is in read-only mode")
            return
        
        collection, item_id, _, _ = self.parse_path()
        
        if not item_id:
            self.send_error(400, "PUT requires an item id")
            return
        
        if not collection or self.db.get_collection(collection) is None:
            self.send_error(404, f"Collection '{collection}' not found")
            return
        
        # Parse request body
        content_length = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(content_length).decode()
        
        try:
            item = json.loads(body)
        except json.JSONDecodeError:
            self.send_error(400, "Invalid JSON")
            return
        
        updated = self.db.update_item(collection, item_id, item, partial=False)
        if updated:
            self.db.save()
            self.send_json_response(updated)
        else:
            self.send_error(404, f"Item with id '{item_id}' not found")
    
    def do_PATCH(self):
        """Handle PATCH requests (partial update)"""
        if self.config.get('read_only', False):
            self.send_error(403, "Server is in read-only mode")
            return
        
        collection, item_id, _, _ = self.parse_path()
        
        if not item_id:
            self.send_error(400, "PATCH requires an item id")
            return
        
        if not collection or self.db.get_collection(collection) is None:
            self.send_error(404, f"Collection '{collection}' not found")
            return
        
        # Parse request body
        content_length = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(content_length).decode()
        
        try:
            item = json.loads(body)
        except json.JSONDecodeError:
            self.send_error(400, "Invalid JSON")
            return
        
        updated = self.db.update_item(collection, item_id, item, partial=True)
        if updated:
            self.db.save()
            self.send_json_response(updated)
        else:
            self.send_error(404, f"Item with id '{item_id}' not found")
    
    def do_DELETE(self):
        """Handle DELETE requests"""
        if self.config.get('read_only', False):
            self.send_error(403, "Server is in read-only mode")
            return
        
        collection, item_id, _, _ = self.parse_path()
        
        if not item_id:
            self.send_error(400, "DELETE requires an item id")
            return
        
        if not collection or self.db.get_collection(collection) is None:
            self.send_error(404, f"Collection '{collection}' not found")
            return
        
        deleted = self.db.delete_item(collection, item_id)
        if deleted:
            self.db.save()
            self.send_response(204)
            self.add_cors_headers()
            self.end_headers()
        else:
            self.send_error(404, f"Item with id '{item_id}' not found")


def watch_file(filepath: str, db: Database, interval: float = 1.0):
    """Watch file for changes and reload"""
    last_mtime = os.path.getmtime(filepath)
    
    while True:
        time.sleep(interval)
        try:
            mtime = os.path.getmtime(filepath)
            if mtime != last_mtime:
                print(f"\n{filepath} changed, reloading...")
                db.load()
                last_mtime = mtime
        except Exception as e:
            print(f"Watch error: {e}", file=sys.stderr)


def main():
    parser = argparse.ArgumentParser(
        description='mockapi - Instant mock REST API from JSON files',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
Examples:
  mockapi db.json                    Start server on port 3000
  mockapi db.json --port 8080        Custom port
  mockapi db.json --host 0.0.0.0     Listen on all interfaces
  mockapi db.json --delay 500        Add 500ms delay
  mockapi db.json --static public/   Serve static files
  mockapi db.json --read-only        Disable mutations
  mockapi db.json --quiet            Suppress logging
        '''
    )
    
    parser.add_argument('file', nargs='?', default='db.json',
                        help='JSON file to serve (default: db.json)')
    parser.add_argument('--port', type=int, default=3000,
                        help='Port to listen on (default: 3000)')
    parser.add_argument('--host', default='localhost',
                        help='Host to bind to (default: localhost)')
    parser.add_argument('--delay', type=int, default=0,
                        help='Add delay to responses in milliseconds')
    parser.add_argument('--static', metavar='DIR',
                        help='Serve static files from directory')
    parser.add_argument('--read-only', action='store_true',
                        help='Disable POST/PUT/PATCH/DELETE')
    parser.add_argument('--no-cors', action='store_true',
                        help='Disable CORS headers')
    parser.add_argument('--quiet', action='store_true',
                        help='Suppress request logging')
    parser.add_argument('--watch', action='store_true',
                        help='Watch file for changes and auto-reload')
    parser.add_argument('--version', action='version',
                        version=f'mockapi {__version__}')
    
    args = parser.parse_args()
    
    # Load database
    db = Database(args.file)
    
    # Configure handler
    MockAPIHandler.db = db
    MockAPIHandler.config = {
        'delay': args.delay,
        'static': args.static,
        'read_only': args.read_only,
        'no_cors': args.no_cors,
        'quiet': args.quiet,
    }
    
    # Start file watcher if requested
    if args.watch:
        watcher = threading.Thread(
            target=watch_file,
            args=(args.file, db),
            daemon=True
        )
        watcher.start()
    
    # Start server
    server = HTTPServer((args.host, args.port), MockAPIHandler)
    
    print(f"\nmockapi v{__version__}")
    print(f"Serving {args.file}")
    print(f"\nResources:")
    for collection in db.data.keys():
        count = len(db.data[collection])
        print(f"  /{collection} ({count} items)")
    
    print(f"\nServer running at http://{args.host}:{args.port}/")
    if args.read_only:
        print("⚠️  Read-only mode enabled")
    if args.delay:
        print(f"⏱️  Artificial delay: {args.delay}ms")
    if args.watch:
        print(f"👁️  Watching {args.file} for changes")
    
    print("\nPress Ctrl+C to stop\n")
    
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n\nShutting down...")
        server.shutdown()


if __name__ == '__main__':
    main()
