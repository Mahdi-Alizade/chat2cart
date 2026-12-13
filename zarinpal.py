import time
import uuid
import requests
import config


def get_zarinpal_urls(is_sandbox):
    urls = {}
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
        return {"http": None, "https": None}
    return None


def create_payment_link(amount_toman, description, callback_url, merchant_id="", is_sandbox=None):
    active_merchant = str(merchant_id or "").strip()
    if active_merchant == "":
        active_merchant = config.get_live_zarinpal_merchant_id()

    if active_merchant == "":
        return {
            "ok": False,
            "error": "مرچنت‌کد زرین‌پال برای این فروشگاه تنظیم نشده است. فروشنده باید در تنظیمات پنل مدیریت، مرچنت‌کد یا عبارت mock را وارد کند."
        }

    if active_merchant.lower() == "mock":
        fake_auth = "MOCK_" + uuid.uuid4().hex[:24]
        local_pay_url = f"{callback_url}?Authority={fake_auth}&Status=OK"
        return {
            "ok": True,
            "authority": fake_auth,
            "payment_url": local_pay_url
        }

    sandbox_flag = config.get_live_zarinpal_sandbox() if is_sandbox is None else bool(is_sandbox)
    urls = get_zarinpal_urls(sandbox_flag)
    amount_rial = int(amount_toman) * 10

    payload = {
        "merchant_id": active_merchant,
        "amount": amount_rial,
        "callback_url": callback_url,
        "description": description
    }

    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json"
    }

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
        return {
            "ok": False,
            "error": f"اتصال به درگاه زرین‌پال برقرار نشد. جزئیات: {last_error}"
        }

    data_block = res_json.get("data", {})
    if isinstance(data_block, dict) and data_block.get("code") == 100:
        authority_code = data_block.get("authority", "")
        pay_url = urls["startpay"] + authority_code
        return {
            "ok": True,
            "authority": authority_code,
            "payment_url": pay_url
        }

    return {
        "ok": False,
        "error": str(res_json.get("errors", "خطا در ساخت لینک پرداخت زرین‌پال"))
    }


def verify_payment(amount_toman, authority, merchant_id="", is_sandbox=None):
    active_merchant = str(merchant_id or "").strip()
    if active_merchant == "":
        active_merchant = config.get_live_zarinpal_merchant_id()

    if authority.startswith("MOCK_") or active_merchant.lower() == "mock":
        fake_ref = str(int(time.time()))[-8:]
        return {
            "ok": True,
            "ref_id": fake_ref
        }

    sandbox_flag = config.get_live_zarinpal_sandbox() if is_sandbox is None else bool(is_sandbox)
    urls = get_zarinpal_urls(sandbox_flag)
    amount_rial = int(amount_toman) * 10

    payload = {
        "merchant_id": active_merchant,
        "amount": amount_rial,
        "authority": authority
    }

    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json"
    }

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
        return {
            "ok": False,
            "error": f"خطا در ارتباط با سرور تایید زرین‌پال: {last_error}"
        }

    data_block = res_json.get("data", {})
    if isinstance(data_block, dict):
        status_code = data_block.get("code")
        if status_code == 100 or status_code == 101:
            ref_id = data_block.get("ref_id", "")
            return {
                "ok": True,
                "ref_id": ref_id
            }

    return {
        "ok": False,
        "error": str(res_json.get("errors", "تراکنش تایید نشد"))
    }