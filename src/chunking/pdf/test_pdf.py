from loguru import logger
from src.common.config import set_config_path, get_config_value
from src.chunking.pdf.pdf import Pdf

pdf_path = "tests/artifacts/basic/0_新進同仁入職指南.pdf"
set_config_path('config/my_custom_config.toml')
save_path = get_config_value(['files', 'processed_sources'], 'processed_sources')

pdf = Pdf(pdf_path, md_save_path=save_path)
[print(node, "\n") for node in pdf.nodes]