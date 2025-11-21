from datetime import datetime
import logging
import os

import yaml
from pydantic import BaseModel

from models import PalmLineConfig, AnswerBookConfig

import dotenv
dotenv.load_dotenv()


class Config(BaseModel):
    host: str = "0.0.0.0"
    port: int = 8080
    log_path: str = "./logs"
    log_level: str = "INFO"
    db_url: str = os.environ.get("DATABASE_URL")
    palm_line: PalmLineConfig = PalmLineConfig()
    answer_book: AnswerBookConfig = AnswerBookConfig()


def load_config(path: str = 'config.yaml') -> Config:
    with open(path, 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)

    return Config(**config)


def get_logger(cfg: Config=load_config()) -> logging.Logger:
    log_format = '[%(asctime)s.%(msecs)03d] [%(levelname)s] [%(pathname)s:%(funcName)s:%(lineno)d] - %(message)s'
    if not os.path.exists(cfg.log_path):
        os.mkdir(cfg.log_path)
    logging.basicConfig(
        level=cfg.log_level,
        format=log_format,
        handlers=[
            logging.FileHandler(
                os.path.join(
                    cfg.log_path,
                    datetime.now().strftime("%Y-%m-%d_%H-%M-%S")+'.log'
                ),
                encoding='utf-8'),
            logging.StreamHandler()  # 同时输出到控制台
        ],
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    return logging.getLogger()
