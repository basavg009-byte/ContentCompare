import pytest
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import app, extract_text, extract_components

@pytest.fixture
def client():
    app.config['TESTING'] = True
    with app.test_client() as client:
        yield client

def test_app_exists():
    """Test that Flask app is created"""
    assert app is not None

def test_index_page(client):
    """Test home page loads"""
    response = client.get('/')
    assert response.status_code == 200

def test_extract_text_removes_headers():
    """Test that extract_text removes header-container"""
    html = '<div id="header-container"><h1>Header</h1></div><p>Content</p>'
    result = extract_text(html)
    assert 'header' not in result
    assert 'content' in result

def test_extract_text_removes_header_divs():
    """Test that extract_text removes div.header"""
    html = '<div class="header">Header Nav</div><p>Main Content</p>'
    result = extract_text(html)
    assert 'header' not in result
    assert 'main' in result

def test_extract_components():
    """Test component extraction from HTML"""
    html = '''
    <div data-component="Hero Banner">Content</div>
    <div data-component="Featured Products">Products</div>
    <div class="header"><div data-component="Nav">Nav</div></div>
    '''
    components = extract_components(html)
    # Should extract Hero Banner and Featured Products, but not Nav (in header)
    assert "Hero Banner" in components
    assert "Featured Products" in components
    assert "Nav" not in components

def test_extract_components_empty():
    """Test component extraction with no components"""
    html = '<div>No components here</div>'
    components = extract_components(html)
    assert len(components) == 0
