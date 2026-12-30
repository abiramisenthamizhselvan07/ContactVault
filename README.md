# ContactVault – Contact Book using Hash Table

**Domain:** Data Structures and Algorithms
**Type:** Application development
**Technologies:** Python (Tkinter), HTML/CSS/JavaScript (web version)

## Problem statement
Contacts must be found quickly. This project builds a contact book on top of a **custom hash table** (no built-in `dict` used for storage) with **collision handling**.

## Features
- Custom hash table with 3 collision strategies: **separate chaining**, **linear probing**, **quadratic probing**
- 4 hash functions: djb2, polynomial, FNV-1a, and a deliberately weak sum-of-characters function (to demonstrate collisions)
- Dynamic resizing (rehashing when load factor > 0.7) and tombstones for deletion
- Two indexes: by name and by phone number (O(1) average lookup)
- Login / Register with salted PBKDF2 password hashing and lockout after 3 failed attempts
- Per-user contact books, favorites, groups, live search, undo delete, CSV import/export
- **Hash Table Lab:** live table view, collision highlighting, bucket histogram, step-by-step lookup trace, benchmark vs. list search
- Light / dark theme

## Time complexity
| Operation | Average | Worst case |
|-----------|---------|-----------|
| Insert    | O(1)    | O(n)      |
| Search    | O(1)    | O(n)      |
| Delete    | O(1)    | O(n)      |

Partial/prefix search is O(n) because a hash table cannot search by prefix.

## How to run
### Desktop app (Python)
```bash
python contact_vault.py
```
Requires Python 3 only (Tkinter is built in).

### Web version
Open `index.html` in any browser (works on phone and laptop). Data is stored in the browser's local storage.

## Project structure
```
ContactVault/
├── contact_vault.py   # full desktop app (hash table + auth + contacts + GUI)
├── index.html         # web / mobile version
├── README.md
└── .gitignore
```
Project updated successfully.
