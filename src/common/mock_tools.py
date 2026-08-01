"""
示例自定义工具集：演示如何注册 Tool 供 Agent 调用
"""
from __future__ import annotations

import math
import random
from datetime import datetime
from typing import Any, AsyncIterator, Optional

from pydantic import BaseModel, Field

from openjiuwen.core.foundation.tool.base import Tool, ToolCard


class CalculatorInput(BaseModel):
    expression: str = Field(description="数学表达式，支持 + - * / ** sqrt sin cos 等，例如: (2+3)*4")


def _build_calculator_card() -> ToolCard:
    return ToolCard(
        id="calculator",
        name="calculator",
        description="计算数学表达式的结果。当需要做任何算术运算、解方程、单位换算等数学计算时使用此工具。",
        input_params=CalculatorInput,
        properties={},
        parallel_safe=True,
        stateless=True,
    )


def _safe_eval(expr: str) -> tuple[Any, Optional[str]]:
    allowed = {
        "abs": abs, "round": round, "min": min, "max": max,
        "sqrt": math.sqrt, "sin": math.sin, "cos": math.cos,
        "tan": math.tan, "log": math.log, "log10": math.log10,
        "exp": math.exp, "pi": math.pi, "e": math.e,
        "pow": pow, "floor": math.floor, "ceil": math.ceil,
    }
    try:
        return eval(expr, {"__builtins__": {}}, allowed), None
    except Exception as e:
        return None, str(e)


class CalculatorTool(Tool):
    """通用计算器工具：安全地计算数学表达式"""

    def __init__(self) -> None:
        super().__init__(card=_build_calculator_card())

    async def invoke(self, inputs: Any, **kwargs: Any) -> dict:
        expr = inputs.expression if hasattr(inputs, "expression") else inputs.get("expression")
        result, err = _safe_eval(str(expr))
        if err is None:
            return {
                "status": "success",
                "expression": expr,
                "result": result,
                "note": f"计算结果 {expr} = {result}",
            }
        return {
            "status": "error",
            "expression": expr,
            "error": err,
            "note": f"表达式计算失败: {err}",
        }

    async def stream(self, inputs: Any, **kwargs: Any) -> AsyncIterator[dict]:
        yield await self.invoke(inputs, **kwargs)


class WeatherInput(BaseModel):
    city: str = Field(description="城市名称，如：北京、上海、深圳、New York")
    date: str = Field(description="查询日期，YYYY-MM-DD 格式，留空表示今天", default="")


def _build_weather_card() -> ToolCard:
    return ToolCard(
        id="query_weather",
        name="query_weather",
        description="查询指定城市指定日期的天气预报，包括温度、天气状况、湿度、风力等信息。",
        input_params=WeatherInput,
        properties={},
        parallel_safe=True,
        stateless=True,
    )


WEATHER_DB = {
    "北京":   {"base_temp": 25, "base_humidity": 45, "conditions": ["晴", "多云", "阴"]},
    "上海":   {"base_temp": 28, "base_humidity": 70, "conditions": ["多云", "小雨", "晴"]},
    "广州":   {"base_temp": 32, "base_humidity": 80, "conditions": ["阵雨", "多云", "晴"]},
    "深圳":   {"base_temp": 31, "base_humidity": 75, "conditions": ["多云", "雷阵雨", "晴"]},
    "杭州":   {"base_temp": 27, "base_humidity": 65, "conditions": ["小雨", "多云", "晴"]},
    "成都":   {"base_temp": 24, "base_humidity": 75, "conditions": ["多云", "阴", "小雨"]},
    "西安":   {"base_temp": 26, "base_humidity": 50, "conditions": ["晴", "多云", "阴"]},
    "default": {"base_temp": 25, "base_humidity": 60, "conditions": ["晴", "多云", "阴", "小雨"]},
}


def _gen_advice(cond: str, temp: int, hum: int, wind: int) -> str:
    tips = []
    if "雨" in cond:
        tips.append("出门请携带雨伞")
    if temp >= 32:
        tips.append("天气炎热，注意防暑降温")
    elif temp <= 10:
        tips.append("气温较低，注意保暖")
    if hum >= 80:
        tips.append("湿度较大，体感可能闷热")
    if wind >= 4:
        tips.append("风力较大，避免高层作业")
    return "；".join(tips) if tips else "天气舒适，适宜出行"


class WeatherTool(Tool):
    """模拟天气查询工具（演示用途，返回模拟数据）"""

    def __init__(self) -> None:
        super().__init__(card=_build_weather_card())

    async def invoke(self, inputs: Any, **kwargs: Any) -> dict:
        city = inputs.city if hasattr(inputs, "city") else inputs.get("city", "")
        date = inputs.date if hasattr(inputs, "date") else inputs.get("date", "")
        city_key = city if city in WEATHER_DB else "default"
        data = WEATHER_DB[city_key]
        date_str = date or datetime.now().strftime("%Y-%m-%d")
        seed = hash(f"{city}-{date_str}") % 1000
        rng = random.Random(seed)
        temp = data["base_temp"] + rng.randint(-3, 3)
        humidity = data["base_humidity"] + rng.randint(-10, 10)
        condition = rng.choice(data["conditions"])
        wind_level = rng.randint(1, 4)
        temp_low = temp - rng.randint(3, 6)
        temp_high = temp + rng.randint(1, 4)
        return {
            "status": "success",
            "city": city,
            "date": date_str,
            "weather_condition": condition,
            "temperature_celsius": temp,
            "temperature_low": temp_low,
            "temperature_high": temp_high,
            "humidity_percent": humidity,
            "wind_level": wind_level,
            "advice": _gen_advice(condition, temp, humidity, wind_level),
        }

    async def stream(self, inputs: Any, **kwargs: Any) -> AsyncIterator[dict]:
        yield await self.invoke(inputs, **kwargs)


class DateTimeInput(BaseModel):
    timezone: Optional[str] = Field(description="时区，如 Asia/Shanghai，默认本地时区", default=None)


def _build_datetime_card() -> ToolCard:
    return ToolCard(
        id="get_current_datetime",
        name="get_current_datetime",
        description="获取当前的日期和时间，包括星期几。当需要知道现在是什么时间或日期时使用此工具。",
        input_params=DateTimeInput,
        properties={},
        parallel_safe=True,
        stateless=False,
    )


class DateTimeTool(Tool):
    """获取当前日期时间工具"""

    def __init__(self) -> None:
        super().__init__(card=_build_datetime_card())

    async def invoke(self, inputs: Any, **kwargs: Any) -> dict:
        now = datetime.now()
        weekdays = ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"]
        return {
            "status": "success",
            "date": now.strftime("%Y-%m-%d"),
            "time": now.strftime("%H:%M:%S"),
            "datetime": now.strftime("%Y-%m-%d %H:%M:%S"),
            "weekday": weekdays[now.weekday()],
            "timestamp": now.timestamp(),
            "note": f"现在是 {now.strftime('%Y年%m月%d日 %H:%M')} {weekdays[now.weekday()]}",
        }

    async def stream(self, inputs: Any, **kwargs: Any) -> AsyncIterator[dict]:
        yield await self.invoke(inputs, **kwargs)


def get_default_tools() -> list[Tool]:
    """返回默认工具集"""
    return [CalculatorTool(), WeatherTool(), DateTimeTool()]
