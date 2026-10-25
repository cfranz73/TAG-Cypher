TAG Cypher - web version
========================
Upload EVERYTHING in this folder to your website (keep the folder structure):

  index.html   style.css   app.js   cipher.js   print_layout.js   worksheet.js   favicon.png
  art/backgrounds.js  art/bg/*.jpg   (generated: run build_exe.bat, or build_assets.py, after adding new art/output_###.png files)
  sounds/*.mp3  (4 files)

It is plain HTML/CSS/JavaScript: no server code, no build step, no libraries.
It works from any folder or sub-folder (all links are relative), e.g.
  https://yoursite.com/tagcypher/index.html

Tips
- Use https:// : the Copy / Paste buttons need a secure page in most browsers.
- To test on your own computer, just double-click index.html.
- Direction setting: CLOCKWISE_RAISES_KEY at the top of app.js.
