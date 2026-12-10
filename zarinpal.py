import requests
import config


def get_zarinpal_urls():
    urls = {}
    if config.ZARINPAL_SANDBOX:
        urls["request"] = "https://sandbox.zarinpal.com/pg/v4/payment/request.json"
        urls["verify"] = "https://sandbox.zarinpal.com/pg/v4/payment/verify.json"
        urls["startpay"] = "https://sandbox.zarinpal.com/pg/StartPay/"
    else:
        urls["request"] = "https://payment.zarinpal.com/pg/v4/payment/request.json"
        urls["verify"] = "https://payment.zarinpal.com/pg/v4/payment/verify.json"
        urls["startpay"] = "https://payment.zarinpal.com/pg/StartPay/"
    return urls


def create_payment_link(amount_toman, description, callback_url):
    if config.ZARINPAL_MERCHANT_ID == "":
        err_res = {}
        err_res["ok"] = False
        err_res["error"] = "Merchant ID تنظیم نشده است"
        return err_res

    urls = get_zarinpal_urls()
    amount_rial = int(amount_toman) * 10

    payload = {}
    payload["merchant_id"] = config.ZARINPAL_MERCHANT_ID
    payload["amount"] = amount_rial
    payload["callback_url"] = callback_url
    payload["description"] = description

    headers = {}
    headers["Content-Type"] = "application/json"
    headers["Accept"] = "application/json"

    try:
        response = requests.post(urls["request"], json=payload, headers=headers, timeout=15)
        res_json = response.json()
    except Exception as exc:
        err_res = {}
        err_res["ok"] = False
        err_res["error"] = str(exc)
        return err_res

    data_block = res_json.get("data", {})
    if isinstance(data_block, dict) and data_block.get("code") == 100:
        authority_code = data_block.get("authority", "")
        pay_url = urls["startpay"] + authority_code

        ok_res = {}
        ok_res["ok"] = True
        ok_res["authority"] = authority_code
        ok_res["payment_url"] = pay_url
        return ok_res

    err_res = {}
    err_res["ok"] = False
    err_res["error"] = str(res_json.get("errors", "خطا در ساخت لینک پرداخت زرین‌پال"))
    return err_res


def verify_payment(amount_toman, authority):
    urls = get_zarinpal_urls()
    amount_rial = int(amount_toman) * 10

    payload = {}
    payload["merchant_id"] = config.ZARINPAL_MERCHANT_ID
    payload["amount"] = amount_rial
    payload["authority"] = authority

    headers = {}
    headers["Content-Type"] = "application/json"
    headers["Accept"] = "application/json"

    try:
        response = requests.post(urls["verify"], json=payload, headers=headers, timeout=15)
        res_json = response.json()
    except Exception as exc:
        err_res = {}
        err_res["ok"] = False
        err_res["error"] = str(exc)
        return err_res

    data_block = res_json.get("data", {})
    if isinstance(data_block, dict):
        status_code = data_block.get("code")
        if status_code == 100 or status_code == 101:
            ref_id = data_block.get("ref_id", "")
            ok_res = {}
            ok_res["ok"] = True
            ok_res["ref_id"] = ref_id
            return ok_res

    err_res = {}
    err_res["ok"] = False
    err_res["error"] = str(res_json.get("errors", "تراکنش تایید نشد"))
    return err_res