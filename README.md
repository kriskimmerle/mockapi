# mockapi

**Instant mock REST API from JSON files** — A Python equivalent of [json-server](https://github.com/typicode/json-server) with zero dependencies.

[![Python 3.7+](https://img.shields.io/badge/python-3.7+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

## Why?

- **json-server** (Node.js) has 74K+ stars and is incredibly useful for frontend development, prototyping, and testing
- No good Python equivalent exists (existing ones are minimal and unmaintained)
- **Pure Python**, zero dependencies — uses only the standard library
- Perfect for Python developers who want a quick mock API without installing Node.js

## Features

✅ **Auto-generate REST API** from JSON file structure  
✅ **Full CRUD operations** (GET, POST, PUT, PATCH, DELETE)  
✅ **Filtering** via query parameters  
✅ **Sorting** with `_sort` and `_order`  
✅ **Pagination** with `_page` and `_limit` (includes Link headers)  
✅ **Full-text search** with `q` parameter  
✅ **Nested resources** (e.g., `/users/1/posts`)  
✅ **CORS enabled** by default  
✅ **Auto-persist** changes to JSON file  
✅ **Static file serving**  
✅ **Artificial delay** simulation  
✅ **File watching** with auto-reload  
✅ **Read-only mode** for safe demos  

## Installation

### Direct download (no installation needed)

```bash
curl -O https://raw.githubusercontent.com/kriskimmerle/mockapi/main/mockapi.py
chmod +x mockapi.py
```

### Or clone the repo

```bash
git clone https://github.com/kriskimmerle/mockapi.git
cd mockapi
```

### Or install with pip (coming soon to PyPI)

```bash
pip install mockapi
```

## Quick Start

### 1. Create a `db.json` file

```json
{
  "users": [
    {"id": 1, "name": "Alice", "email": "alice@example.com"},
    {"id": 2, "name": "Bob", "email": "bob@example.com"}
  ],
  "posts": [
    {"id": 1, "title": "Hello World", "userId": 1},
    {"id": 2, "title": "Second Post", "userId": 1}
  ]
}
```

### 2. Start the server

```bash
python mockapi.py db.json
```

```
mockapi v1.0.0
Serving db.json

Resources:
  /users (2 items)
  /posts (2 items)

Server running at http://localhost:3000/

Press Ctrl+C to stop
```

### 3. Use your API

```bash
# Get all users
curl http://localhost:3000/users

# Get user by id
curl http://localhost:3000/users/1

# Create a new user
curl -X POST http://localhost:3000/users \
  -H "Content-Type: application/json" \
  -d '{"name":"Charlie","email":"charlie@example.com"}'

# Update a user (full replace)
curl -X PUT http://localhost:3000/users/1 \
  -H "Content-Type: application/json" \
  -d '{"name":"Alice Smith","email":"alice.smith@example.com"}'

# Partial update
curl -X PATCH http://localhost:3000/users/1 \
  -H "Content-Type: application/json" \
  -d '{"email":"newemail@example.com"}'

# Delete a user
curl -X DELETE http://localhost:3000/users/2
```

## Usage

```
mockapi [OPTIONS] [FILE]

Options:
  FILE                     JSON file to serve (default: db.json)
  --port PORT              Port to listen on (default: 3000)
  --host HOST              Host to bind to (default: localhost)
  --delay MS               Add delay to responses in milliseconds
  --static DIR             Serve static files from directory
  --read-only              Disable POST/PUT/PATCH/DELETE
  --no-cors                Disable CORS headers
  --quiet                  Suppress request logging
  --watch                  Watch file for changes and auto-reload
  --version                Show version
  --help                   Show help message
```

### Examples

```bash
# Start on custom port
python mockapi.py db.json --port 8080

# Listen on all interfaces
python mockapi.py db.json --host 0.0.0.0

# Simulate slow network (500ms delay)
python mockapi.py db.json --delay 500

# Serve static files alongside API
python mockapi.py db.json --static ./public

# Read-only mode (safe for demos)
python mockapi.py db.json --read-only

# Auto-reload when db.json changes
python mockapi.py db.json --watch

# Quiet mode (no request logs)
python mockapi.py db.json --quiet
```

## API Reference

### Routes

Based on your `db.json` structure, mockapi automatically creates:

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/collection` | Get all items |
| GET | `/collection/:id` | Get item by id |
| POST | `/collection` | Create new item |
| PUT | `/collection/:id` | Replace item |
| PATCH | `/collection/:id` | Update item |
| DELETE | `/collection/:id` | Delete item |

### Filtering

Use any field as a query parameter:

```bash
GET /users?name=Alice
GET /posts?published=true&userId=1
```

### Full-text Search

Use `q` to search across all fields:

```bash
GET /users?q=alice
GET /posts?q=python
```

### Sorting

Sort by field with `_sort` and `_order`:

```bash
GET /users?_sort=name&_order=asc
GET /posts?_sort=id&_order=desc
```

### Pagination

Paginate with `_page` and `_limit`:

```bash
GET /users?_page=1&_limit=10
GET /posts?_page=2&_limit=5
```

Returns `Link` header with pagination links and `X-Total-Count` header.

### Nested Resources

Access related resources:

```bash
GET /users/1/posts   # Get all posts by user 1
```

Works with foreign key convention: `/users/:id/posts` looks for `posts` with `userId` matching `:id`.

### Special Endpoints

```bash
GET /__snapshot      # Get current database state
POST /__reset        # Reset database to original state
```

## Use Cases

### Frontend Development

Run a full REST API backend while developing your React/Vue/Angular app:

```bash
python mockapi.py db.json --watch --delay 200
```

### API Prototyping

Quickly prototype an API structure before building the real backend:

```json
{
  "products": [],
  "categories": [],
  "orders": []
}
```

### Testing & Demos

Use read-only mode for safe demos:

```bash
python mockapi.py demo.json --read-only --static ./demo-site
```

### Learning & Tutorials

Teach REST API concepts without backend complexity.

## Comparison with json-server

| Feature | json-server (Node.js) | mockapi (Python) |
|---------|----------------------|------------------|
| Zero dependencies | ❌ (needs Node.js) | ✅ (stdlib only) |
| CRUD operations | ✅ | ✅ |
| Filtering | ✅ | ✅ |
| Sorting | ✅ | ✅ |
| Pagination | ✅ | ✅ |
| Full-text search | ✅ | ✅ |
| Nested resources | ✅ | ✅ |
| CORS | ✅ | ✅ |
| Static files | ✅ | ✅ |
| File watching | ✅ | ✅ |
| Custom routes | ✅ | ⏳ (future) |
| Middleware | ✅ | ⏳ (future) |
| GraphQL | ✅ | ❌ |

## Requirements

- Python 3.7+
- No external dependencies (uses only standard library)

## License

MIT License - see [LICENSE](LICENSE) file

## Contributing

Contributions welcome! Please feel free to submit a Pull Request.

## Author

Built by [Kris Kimmerle](https://github.com/kriskimmerle)

## Acknowledgments

Inspired by [json-server](https://github.com/typicode/json-server) by typicode.
