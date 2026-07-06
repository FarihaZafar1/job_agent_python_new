#!/bin/bash
# Setup script — run once after pip install -r requirements.txt

echo "📦 Downloading spaCy English model..."
python -m spacy download en_core_web_sm

echo "🌐 Installing Playwright browsers..."
playwright install chromium

echo "📁 Creating data directories..."
mkdir -p data assets

echo "✅ Setup complete!"
echo ""
echo "Next steps:"
echo "1. cp .env.example .env"
echo "2. Fill in .env with your API keys"
echo "3. Place your CV PDF at: assets/Fariha_Zafar_CV.pdf"
echo "4. Run: python -m app.main"
