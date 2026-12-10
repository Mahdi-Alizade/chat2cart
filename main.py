from fastapi import FastAPI
from pydantic import BaseModel
import uvicorn
import config
import database

app = FastAPI(title="Chat2Cart Core API")


class ChatMessageRequest(BaseModel):
    customer_id: str
    text: str


@app.on_event("startup")
def startup_event():
    database.init_db()
    missing = config.check_missing_secrets()
    if len(missing) > 0:
        print("Warning: some env keys are not set yet:", missing)


@app.get("/")
def health_check():
    res = {}
    res["service"] = "chat2cart"
    res["status"] = "running"
    res["env"] = config.APP_ENV
    return res


@app.get("/products")
def list_store_products():
    items = database.get_all_products()
    response_data = {}
    response_data["count"] = len(items)
    response_data["items"] = items
    return response_data


@app.post("/test-chat")
def test_customer_chat(payload: ChatMessageRequest):
    user_id = payload.customer_id
    msg = payload.text

    matched_product = database.find_product_by_keyword(msg)

    if matched_product is not None:
        p_name = matched_product["name"]
        p_price = matched_product["price"]
        p_stock = matched_product["stock"]

        if p_stock > 0:
            reply = f"محصول {p_name} موجود است. قیمت: {p_price} تومان (موجودی: {p_stock} عدد). برای ثبت سفارش تعداد را بفرستید."
        else:
            reply = f"متاسفانه موجودی {p_name} در حال حاضر تمام شده است."
    else:
        reply = "سلام! برای استعلام قیمت و موجودی، نام محصول مورد نظرتان را بنویسید."

    result = {}
    result["customer_id"] = user_id
    result["reply"] = reply
    return result


if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=config.APP_PORT, reload=True)