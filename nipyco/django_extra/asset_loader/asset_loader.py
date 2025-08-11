import uuid

from django.templatetags.static import static
from django.utils.safestring import mark_safe
from jsmin import jsmin


class AssetLoader:
    def __init__(self, *, is_deferred: bool = True):
        self.scripts = []
        self.combined_script_id = f"combined_script_{uuid.uuid4().hex}"
        self.is_deferred = is_deferred

    def add_asset(self, file):
        file_url = static(file)
        file_extension = file.split(".")[-1].lower()
        file_id = file.replace("/", "_").replace(".", "_")

        assert file_extension in [
            "css",
            "js",
        ], "File extension must be either css or js"

        if file_extension == "css":
            self._add_css(file_id, file_url)
        else:
            self._add_js(file_id, file_url)

    def _add_css(self, file_id, file_url):
        self.scripts.append(f"""
            if (!document.getElementById('{file_id}')) {{
                var link = document.createElement('link');
                link.id = '{file_id}';
                link.rel = 'stylesheet';
                link.type = 'text/css';
                link.href = '{file_url}';
                document.head.appendChild(link);
            }}
        """)

    def _add_js(self, file_id, file_url):
        self.scripts.append(f"""
            if (!document.getElementById('{file_id}')) {{
                var script = document.createElement('script');
                script.id = '{file_id}';
                script.type = 'text/javascript';
                script.src = '{file_url}';
                script.defer = {"true" if self.is_deferred else "false"};
                document.head.appendChild(script);
            }}
        """)

    def get_combined_script(self):
        if not self.scripts:
            return ""

        combined_script = """
        <script id="{combined_script_id}">
        (function() {{
            {scripts}
            var scriptElement = document.getElementById('{combined_script_id}');
            scriptElement.parentNode.removeChild(scriptElement);
        }})();
        </script>
        """.format(
            combined_script_id=self.combined_script_id, scripts="\n".join(self.scripts)
        )

        return mark_safe(jsmin(combined_script))
