@echo off
echo Building LoRA Caption Tool...
pip install pyinstaller customtkinter Pillow requests
pyinstaller --clean --onefile --noconsole --name "LoRA_caption_tool" --add-data "batch_caption.py;." --add-data "generate_glossary.py;." gui.py
echo Done! Output: dist\LoRA_caption_tool.exe
pause
