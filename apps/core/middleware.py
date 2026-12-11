def real_ip(get_response):
    """Take the visitor's address from our own proxy. Only for use behind one that sets it."""

    def middleware(request):
        forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
        # The last entry is the one our proxy added. Any before it can be made up.
        if address := forwarded.rsplit(",", 1)[-1].strip():
            request.META["REMOTE_ADDR"] = address
        return get_response(request)

    return middleware
