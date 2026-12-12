import time
import uuid
import requests
import config


def get_zarinpal_urls():
    urls = {}
    is_sandbox = config.get_live_zarinpal_sandbox()
    if is_sandbox:
        urls["request"] = "https://sandbox.zarinpal.com/pg/v4/payment/request.json"
        urls["verify"] = "https://sandbox.zarinpal.com/pg/v4/payment/verify.json"
        urls["startpay"] = "https://sandbox.zarinpal.com/pg/StartPay/"
    else:
        urls["request"] = "https://payment.zarinpal.com/pg/v4/payment/request.json"
        urls["verify"] = "https://payment.zarinpal.com/pg/v4/payment/verify.json"
        urls["startpay"] = "https://payment.zarinpal.com/pg/StartPay/"
    return urls


def get_zarinpal_proxies():
    use_direct = config.get_live_zarinpal_direct()
    if use_direct:
        direct_map = {}
        direct_map["http"] = None
        direct_map["https"] = None
        return direct_map
    return None


def create_payment_link(amount_toman, description, callback_url):
    merchant_id = config.get_live_zarinpal_merchant_id()
    if merchant_id == "":
        err_res = {}
        err_res["ok"] = False
        err_res["error"] = "Merchant ID تنظیم نشده است"
        return err_res

    if merchant_id.lower() == "mock":
        fake_auth = "MOCK_" + uuid.uuid4().hex[:24]
        local_pay_url = f"{callback_url}?Authority={fake_auth}&Status=OK"
        ok_res = {}
        ok_res["ok"] = True
        ok_res["authority"] = fake_auth
        ok_res["payment_url"] = local_pay_url
        return ok_res

    urls = get_zarinpal_urls()
    amount_rial = int(amount_toman) * 10

    payload = {}
    payload["merchant_id"] = merchant_id
    payload["amount"] = amount_rial
    payload["callback_url"] = callback_url
    payload["description"] = description

    headers = {}
    headers["Content-Type"] = "application/json"
    headers["Accept"] = "application/json"

    req_proxies = get_zarinpal_proxies()
    max_attempts = 3
    attempt = 1
    last_error = ""
    res_json = None

    while attempt <= max_attempts:
        try:
            response = requests.post(
                urls["request"],
                json=payload,
                headers=headers,
                proxies=req_proxies,
                timeout=25
            )
            res_json = response.json()
            break
        except Exception as exc:
            last_error = str(exc)
            if attempt < max_attempts:
                time.sleep(2)
            attempt = attempt + 1

    if res_json is None:
        err_res = {}
        err_res["ok"] = False
        err_res["error"] = f"اتصال به درگاه زرین‌پال برقرار نشد (اگر فیلترشکن سیستم روشن است، آن را روی حالت غیرتونل بگذارید یا ZARINPAL_MERCHANT_ID=mock تست کنید). جزئیات: {last_error}"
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
    merchant_id = config.get_live_zarinpal_merchant_id()

    if authority.startswith("MOCK_") or merchant_id.lower() == "mock":
        fake_ref = str(int(time.time()))[-8:]
        ok_res = {}
        ok_res["ok"] = True
        ok_res["ref_id"] = fake_ref
        return ok_res

    urls = get_zarinpal_urls()
    amount_rial = int(amount_toman) * 10

    payload = {}
    payload["merchant_id"] = merchant_id
    payload["amount"] = amount_rial
    payload["authority"] = authority

    headers = {}
    headers["Content-Type"] = "application/json"
    headers["Accept"] = "application/json"

    req_proxies = get_zarinpal_proxies()
    max_attempts = 3
    attempt = 1
    last_error = ""
    res_json = None

    while attempt <= max_attempts:
        try:
            response = requests.post(
                urls["verify"],
                json=payload,
                headers=headers,
                proxies=req_proxies,
                timeout=25
            )
            res_json = response.json()
            break
        except Exception as exc:
            last_error = str(exc)
            if attempt < max_attempts:
                time.sleep(2)
            attempt = attempt + 1

    if res_json is None:
        err_res = {}
        err_res["ok"] = False
        err_res["error"] = f"خطا در ارتباط با سرور تایید زرین‌پال: {last_error}"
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