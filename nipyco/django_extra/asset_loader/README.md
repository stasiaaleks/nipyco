# Django Asset Loader

A smart Django template tag system that automatically manages CSS and JavaScript assets for widgets, forms, and components by dynamically injecting them into the page `<head>` only when needed.

## The Problem

Managing CSS and JavaScript assets for individual widgets, forms, banners, and components in Django applications is problematic:

- **Base Template Bloat**: Including all possible styles in `base.html` leads to massive CSS files loaded on every page
- **HTML Standards Violation**: Adding `<link>` tags directly in widgets breaks HTML structure and best practices
- **Asset Duplication**: Multiple widgets using the same styles can cause duplicate CSS loads

## The Solution

Django Asset Loader provides a clean, declarative way to load assets exactly when and where they're needed:

### **Key Features**

- **Declarative Asset Loading**: Use simple template tags to declare required assets
- **Automatic Head Injection**: Assets are automatically injected into the page `<head>`
- **Deduplication**: Same assets are loaded only once per page, regardless of how many times they're declared

### **How It Works**

1. **Declare Assets**: Use `{% load_block_assets %}` tag in your templates
2. **Smart Injection**: Assets are automatically injected into the page `<head>`
3. **Deduplication**: Duplicate requests for the same asset are ignored
4. **Clean HTML**: Your widget HTML remains clean and standards-compliant

## Installation & Usage

### 1. Add to Django Settings

Add the app to your `INSTALLED_APPS`:

```python
INSTALLED_APPS = [
    # ... your other apps
    'nipyco.django_extra.asset_loader',
]
```

### 2. Basic Usage

Load the template tag and declare your assets:

```html
<!-- templates/components/banner_section_block.html -->
{% load asset_loader %}
<!-- Declare assets for this component -->
{% load_block_assets 'css/banner_section_block.css' %}

<div class="banner-widget">
    <h2>Welcome to Our Site</h2>
    <p>This banner has its styles automatically loaded!</p>
</div>
```

### 3. Multiple Assets

Load multiple CSS and JavaScript files:

```html
{% load asset_loader %}

{% load_block_assets
    'css/contact_form.css'
    'js/contact_form_validation.js'
    'css/form_styles.css' %}

<form class="contact-form">
    <!-- Form content -->
</form>
```

### 4. JavaScript Loading Options

Control JavaScript loading behavior:

```html
<!-- Deferred loading (default) -->
{% load_block_assets 'js/widget.js' %}

<!-- Immediate loading -->
{% load_block_assets 'js/critical.js' is_deferred=False %}
```
