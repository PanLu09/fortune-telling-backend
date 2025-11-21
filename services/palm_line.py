import base64
from datetime import datetime
from typing import List, Optional
import json

import cv2
from fastapi import HTTPException

import numpy as np
from PIL import ImageFont, Image, ImageDraw
from openai import OpenAI
from ultralytics import YOLO

from config import get_logger, load_config
from models import Message, PalmLineConfig
from tools import call_llm

logger = get_logger()

PROMPT = {
    "system": f"""现在是{datetime.now().strftime("%Y-%m-%d")}，你是一位精通手相学的分析师。
        
你的工作是根据用户上传的手掌照片中检测到的关键点位置，结合手相学知识进行深度解读。每个关键点都包含 x, y 坐标信息。

请遵循以下解读格式：

**手相概述**:
- 简要说明检测到的各条线的基本情况
- 整体手相特征
- 关键点分布的整体特点

**详细分析**:
1. 命运线分析
   - 关键点分布和走向
   - 线的长度、深度、清晰度
   - 与事业、财运的关系
   - 对未来的启示

2. 智慧线分析
   - 关键点分布和走向
   - 线的特征和形态
   - 与思维方式和决策能力的关系
   - 对个人发展的建议

3. 感情线分析
   - 关键点分布和走向
   - 线的形态和特点
   - 与感情生活的关系
   - 对感情发展的建议

4. 生命线分析
   - 关键点分布和走向
   - 线的长度和形态
   - 与健康状况的关系
   - 对生活方式的建议

**综合建议**:
- 3-5条具体可行的建议，帮助用户更好地把握人生方向
- 需要注意的方面
- 可以重点发展的领域

用专业且易懂的语言解读手相，让用户从中获得有价值的参考。既要体现专业性，又要注重实用性。

当用户进行追问时，请基于之前的手相分析结果，结合用户的具体问题，提供更深入的分析和建议。""",

    "follow_up": """
请基于之前的手相分析结果，回答用户的具体问题。回答时请：
1. 直接针对用户的问题
2. 结合之前分析的手相特征
3. 提供具体的建议和指导
4. 保持专业性和实用性
""",

    "first_query": """
请根据以上检测到的关键点位置信息，按照你的解读格式进行分析。特别注意：
1. 关键点的分布和走向
2. 各条线的长度和形态特征
3. 关键点之间的相对位置关系
4. 整体手相特征
""",
}


class PalmLine:
    def __init__(self, cfg=load_config()):
        self.color_map = {
            0: (255, 0, 0),  # fate 命运线
            1: (0, 255, 0),  # head 智慧线
            2: (0, 0, 255),  # heart 感情线
            3: (255, 255, 0)  # life 生命线
        }
        self.line_names = {
            0: "命运线",
            1: "智慧线",
            2: "感情线",
            3: "生命线"
        }

        self.model = YOLO(cfg.palm_line.model_path)

    def query(self, im_base64: str = None, user_query: str = None, history: Optional[list] = None, stream=False):
        total_query = ""

        if im_base64 is None and history is None:
            logger.warning("图片和历史数据都不存在")
            raise HTTPException(status_code=400, detail="图片和历史数据都不存在")
        out_base64img = None
        if im_base64:
            img_cv = self.base64_to_img(im_base64)
            palm_data, result_img = self.im_infer(img_cv)
            out_base64img = self.img_to_base64(result_img)

            # 构造手相描述
            line_descriptions = []
            for i, points in enumerate(palm_data):
                line_name = ["命运线", "智慧线", "感情线", "生命线"][i]
                points_str = "\n".join([f"  - 点 {j + 1}: (x={pt[0]}, y={pt[1]})" for j, pt in enumerate(points)])
                line_descriptions.append(f"{line_name}关键点：\n{points_str}")
            total_query+= f"手相检测数据：\n\n{chr(10).join(line_descriptions)}\n\n"+PROMPT["first_query"]

        if user_query:
            total_query += f"用户追问：{user_query}\n\n"+PROMPT["follow_up"]

        if history:
            messages = [
                {"role": "system", "content": PROMPT["system"]},
                
            ]
            for msg in history[1:]:
                messages.append({"role": msg.role, "content": msg.content})
        else:
            messages = [{"role": "system", "content": PROMPT["system"]}]

        messages.append({"role": "user", "content": total_query})

        if stream:
            def generate_stream():
                resp = call_llm(messages, stream=True)
                if im_base64:
                    # yield {"out_img": out_base64img}
                    yield json.dumps({"out_img": out_base64img})
                for i in resp:
                    yield json.dumps({"response": i.choices[0].delta.content})
            return generate_stream()
        else:
            response = call_llm(messages)
            return {"out_img": out_base64img, "response": response.choices[0].message.content}

    def im_infer(self, img_cv: np.array) -> tuple[list, np.ndarray]:
        """
        单张图像推理
        :param img_cv: array格式的图片(BGR)
        :return: 处理后的图片和推理的关键点信息
        """
        try:
            results = self.model.predict(img_cv)
            # 处理检测结果
            points = {0: [], 1: [], 2: [], 3: []}
            for i in range(len(results[0].keypoints.xy)):
                for j in range(len(results[0].keypoints.xy[i])):
                    x = int(results[0].keypoints.xy[i][j][0])
                    y = int(results[0].keypoints.xy[i][j][1])
                    cls = int(results[0].boxes.cls[i])
                    points[cls].append([x, y])
        except Exception as e:
            logger.error(e)
            raise HTTPException(status_code=500, detail="Model Inference Error")

        # 在图像上绘制检测到的线条
        result_img = img_cv.copy()
        height, width = result_img.shape[:2]
        point_radius = max(2, int(min(width, height) * 0.005))
        font_size = max(20, int(min(width, height) * 0.02))
        result_img_rgb = cv2.cvtColor(result_img, cv2.COLOR_BGR2RGB)
        pil_img = Image.fromarray(result_img_rgb)
        draw = ImageDraw.Draw(pil_img)

        # 绘制点
        for cls, pts in points.items():
            for pt in pts:
                x, y = pt
                draw.ellipse([x - point_radius, y - point_radius, x + point_radius, y + point_radius],
                             fill=self.color_map[cls])

        # 加载字体
        font = self._load_font(font_size)

        # 绘制文字
        for cls, pts in points.items():
            if pts:
                text = self.line_names[cls]
                text_bbox = draw.textbbox((0, 0), text, font=font)
                text_width = text_bbox[2] - text_bbox[0]
                text_height = text_bbox[3] - text_bbox[1]

                x = pts[0][0]
                y = pts[0][1] - text_height - 5

                overlay = Image.new('RGBA', pil_img.size, (0, 0, 0, 0))
                draw_overlay = ImageDraw.Draw(overlay)
                draw_overlay.rectangle([(x - 5, y), (x + text_width + 5, y + text_height + 10)],
                                       fill=self.color_map[cls] + (77,))

                pil_img = Image.alpha_composite(pil_img.convert('RGBA'), overlay)
                draw = ImageDraw.Draw(pil_img)

                draw.text((x, y), text, font=font, fill=(255, 255, 255))

        # 将PIL图像转换为OpenCV格式
        result_img = cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)

        palm_data = [points[i] for i in range(4)]

        return palm_data, result_img

    @staticmethod
    def base64_to_img(base64_str: str) -> np.array:
        try:
            imdata = base64.b64decode(base64_str)
            cv_img = cv2.imdecode(np.frombuffer(imdata, np.uint8), cv2.IMREAD_COLOR)
            if cv_img is None:
                raise HTTPException(status_code=400, detail="图像解码失败")
            else:
                return cv_img
        except Exception as e:
            logger.error(e)

    @staticmethod
    def img_to_base64(img: np.array) -> str:
        success, encoded_img = cv2.imencode(".jpg", img)
        if not success:
            raise HTTPException(status_code=500, detail="图像编码失败")
        out_img = base64.b64encode(encoded_img.tobytes()).decode('utf-8')
        return out_img

    @staticmethod
    def _load_font(font_size: float) -> ImageFont:
        try:
            font = ImageFont.truetype("./assets/simhei.ttf", font_size)
        except Exception as e:
            logger.warning("SimHei.ttf is not found, used NotoSansCJK instead: {}".format(e))
            try:
                font = ImageFont.truetype("NotoSansCJK-Regular.ttc", font_size)
            except Exception as e:
                logger.warning("NotoSansCJK-Regular.ttc is not found, used the default setting instead: {}".format(e))
                font = ImageFont.load_default()
        return font
