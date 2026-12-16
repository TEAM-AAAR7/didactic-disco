from pathlib import Path

def patch(path, replacements):
    p = Path(path)
    text = p.read_text(encoding="utf-8")
    for old, new in replacements:
        count = text.count(old)
        if count != 1:
            raise SystemExit(f"ANCHOR x{count} in {path}: {old[:60]!r}")
        text = text.replace(old, new)
    p.write_text(text, encoding="utf-8")
    print("ok", path)

patch("app/templates/base.html", [
    ('  <title>{% block title %}ARETE Stay.Ahead{% endblock %}</title>',
     '  <title>{% block title %}ARETE Stay.Ahead{% endblock %}</title>\n  <meta name="csrf-token" content="{{ csrf_token() }}">'),
    ('''  <script>
    (function () {
      var t = null;
      try { t = localStorage.getItem("arete.theme"); } catch (e) { }
      if (!t) t = window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
      document.documentElement.setAttribute("data-theme", t);
      document.documentElement.setAttribute("data-bs-theme", t);
    })();
  </script>''',
     '''  <script>window.ARETE_THEME = {{ (current_user.theme if current_user.is_authenticated else None)|tojson }};</script>
  <script>
    (function () {
      var t = window.ARETE_THEME;
      if (!t) { try { t = localStorage.getItem("arete.theme"); } catch (e) { } }
      if (!t) t = window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
      document.documentElement.setAttribute("data-theme", t);
      document.documentElement.setAttribute("data-bs-theme", t);
    })();
  </script>'''),
    ('<span class="avatar">{{ (current_user.name|first_name)[:1]|upper }}</span>',
     '{% if current_user.photo_filename %}<span class="avatar"><img src="{{ url_for(\'auth.profile_photo\') }}" alt="" style="width:100%;height:100%;object-fit:cover;border-radius:inherit"></span>{% else %}<span class="avatar">{{ (current_user.name|first_name)[:1]|upper }}</span>{% endif %}'),
    ('''        <a class="link" href="{{ url_for('auth.change_password') }}"><svg class="ic">
            <use href="#i-key" />
          </svg>Change password</a>{# CHANGE_PASSWORD #}''',
     '''        <a class="link {{ 'on' if bp == 'auth' and request.endpoint == 'auth.profile' }}" href="{{ url_for('auth.profile') }}"><svg class="ic">
            <use href="#i-user" />
          </svg>My profile</a>
        <a class="link" href="{{ url_for('auth.change_password') }}"><svg class="ic">
            <use href="#i-key" />
          </svg>Change password</a>{# CHANGE_PASSWORD #}'''),
])