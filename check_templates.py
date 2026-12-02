from app import create_app

app = create_app()
env = app.jinja_env
bad = 0
for name in env.list_templates(extensions=["html"]):
    try:
        env.get_template(name)
    except Exception as e:
        bad += 1
        print(f"{name}: {e}")
print("All templates OK" if bad == 0 else f"{bad} template(s) with errors")