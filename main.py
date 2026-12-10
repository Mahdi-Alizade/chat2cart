from fastapi import FastAPI
from pydantic import BaseModel
import uvicorn
import config
import database
import sales_agent
import zarinpal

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
    res["zarinpal_sandbox"] = config.ZARINPAL_SANDBOX
    return res


@app.get("/products")
def list_store_products():
    items = database.get_all_products()
    response_data = {}
    response_data["count"] = len(items)
    response_data["items"] = items
    return response_data


@app.get("/orders")
def list_store_orders():
    orders = database.get_all_orders()
    response_data = {}
    response_data["count"] = len(orders)
    response_data["orders"] = orders
    return response_data


@app.post("/test-chat")
def test_customer_chat(payload: ChatMessageRequest):
    user_id = payload.customer_id
    msg = payload.text

    reply_text = sales_agent.process_customer_message(user_id, msg)

    result = {}
    result["customer_id"] = user_id
    result["reply"] = reply_text
    return result


@app.get("/payment/callback")
def zarinpal_callback(Authority: str = "", Status: str = ""):
    if Authority == "":
        return {"ok": False, "message": "کد پیگیری تراکنش ارسال نشده است."}

    order = database.get_order_by_authority(Authority)
    if order is None:
        return {"ok": False, "message": "سفارشی با این کد پیگیری یافت نشد."}

    if Status != "OK":
        return {
            "ok": False,
            "order_id": order["id"],
            "message": "پرداخت توسط کاربر لغو شد یا ناموفق بود."
        }

    verify_res = zarinpal.verify_payment(order["total_amount"], Authority)
    if verify_res.get("ok") is True:
        ref_id = verify_res.get("ref_id", "")
        database.mark_order_paid_and_reduce_stock(order["id"], ref_id)
        return {
            "ok": True,
            "order_id": order["id"],
            "ref_id": ref_id,
            "message": "پرداخت با موفقیت تایید شد و موجودی انبار به‌روزرسانی گردید."
        }

    return {
        "ok": False,
        "order_id": order["id"],
        "message": "تایید تراکنش از سمت درگاه انجام نشد.",
        "detail": verify_res.get("error", "")
    }


if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=config.APP_PORT, reload=True)