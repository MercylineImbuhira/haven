HOTEL MANAGEMENT FRONTEND FILES

Copy the contents of this package into your existing Frontend folder.

Expected structure:
Frontend/
  app.py
  index.html
  customers.html
  rooms.html
  reservations.html
  payments.html
  reports.html
  users.html
  css/style.css
  js/script.js

IMPORTANT:
1. Your Flask app currently uses FRONTEND_DIR as both template_folder and static_folder.
2. Each HTML file links the shared stylesheet at /static/css/style.css and script at /static/js/script.js.
3. Add the page routes shown in app_routes_snippet.py to your existing app.py.
4. The tables and buttons are interface placeholders. They are not yet connected to the database.
