from jinja2 import Environment, FileSystemLoader, select_autoescape
from pathlib import Path
import logging

logger = logging.getLogger(__name__)


## JINJA TEMPLATES
def render_email_template(
    template_name: str,
    client_name: str,
    project: str,
    file_name: str,
    developer_contact_email: str,
    dissemination_email: str,
) -> str:
    """
    Render a Jinja2 template with the given context.
    """

    try:
        # Set up Jinja2 environment
        base_path = f"{Path.cwd()}/src/templates"

        env = Environment(
            loader=FileSystemLoader(base_path),
            autoescape=select_autoescape(enabled_extensions=("html", "xml", "j2")),
        )
        template = env.get_template(template_name)
        return template.render(
            client_name=client_name,
            project=project,
            file_name=file_name,
            developer_contact_email=developer_contact_email,
            dissemination_email=dissemination_email,
        )
    except Exception as e:
        logger.error(
            "Failed to Render Template", extra={"template_name": template_name}
        )
        raise RuntimeError(f"Error rendering template '{template_name}': {e}")
