# -*- coding: utf-8 -*-
"""0.24.0 : page web dans une fenetre de LiveCam, avec WebView2 (le moteur d'Edge, deja present dans
Windows 10 et 11). Qt WebEngine ne convient pas : sa version pip ne lit pas le H.264 de Twitch, et elle
ajouterait plus de 100 Mo. Les quelques fonctions COM utiles sont appelees avec ctypes ; les numeros sont
les places des fonctions dans WebView2.h."""
import ctypes
import os
import struct
import sys
import uuid

from .config import log_exception

LOADER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "webview2", "WebView2Loader.dll")
S_OK, E_NOINTERFACE, E_POINTER = 0, -2147467262, -2147467261
IID_UNKNOWN = "00000000-0000-0000-c000-000000000046"
IID_ENV_DONE = "4e8a3389-c9d8-4bd2-b6b5-124fee6cc14d"
IID_CONTROLLER_DONE = "6c4819f3-c9b7-4260-8127-c9f5bde7f68c"
IID_MESSAGE = "57213f19-00e6-49fa-8e07-898ea01ecbd2"
IID_NEW_WINDOW = "d4c185fe-c81c-4989-97af-2d3fa7ab5651"
IID_WEBVIEW_3 = "a0d6df20-3b92-416d-aa0c-437a9c727857"


class WebViewError(Exception):
    pass


class RECT(ctypes.Structure):
    _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long), ("right", ctypes.c_long), ("bottom", ctypes.c_long)]


def _loader():
    dll = ctypes.WinDLL(LOADER)
    dll.GetAvailableCoreWebView2BrowserVersionString.argtypes = [ctypes.c_wchar_p, ctypes.POINTER(ctypes.c_void_p)]
    dll.GetAvailableCoreWebView2BrowserVersionString.restype = ctypes.c_long
    dll.CreateCoreWebView2EnvironmentWithOptions.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_void_p,
                                                             ctypes.c_void_p]
    dll.CreateCoreWebView2EnvironmentWithOptions.restype = ctypes.c_long
    return dll


def _take_string(ptr):
    """Texte rendu par WebView2, a liberer apres lecture."""
    if not ptr.value:
        return ""
    text = ctypes.wstring_at(ptr.value)
    free = ctypes.windll.ole32.CoTaskMemFree
    free.argtypes, free.restype = [ctypes.c_void_p], None
    free(ptr)
    return text


def version():
    """Version de WebView2 installee, "" si la page ne peut pas s'afficher dans LiveCam."""
    if sys.platform != "win32" or sys.getwindowsversion().major < 10 or struct.calcsize("P") != 8:
        return ""                                        # Windows 7 / 8 : WebView2 n'y est plus mis a jour
    try:
        out = ctypes.c_void_p()
        if _loader().GetAvailableCoreWebView2BrowserVersionString(None, ctypes.byref(out)) != S_OK:
            return ""
        return _take_string(out)
    except OSError:
        return ""


def _call(ptr, index, types=(), *args):
    """Appelle la fonction numero index d'un objet COM."""
    table = ctypes.cast(ptr, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    fn = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *types)(table[index])
    return fn(ptr, *args)


def _check(code, what):
    if code < 0:
        raise WebViewError("%s : 0x%08X" % (what, code & 0xFFFFFFFF))


def _release(ptr):
    if ptr:
        _call(ptr, 2)


class _Handler:
    """Objet COM a une seule fonction (Invoke), appele par WebView2 dans le fil de la fenetre."""
    alive = {}                                           # WebView2 garde l'adresse : Python doit garder l'objet

    def __init__(self, iid, fn, result=False):
        self.iids = (uuid.UUID(IID_UNKNOWN).bytes_le, uuid.UUID(iid).bytes_le)
        self.fn, self.count = fn, 1
        first = ctypes.c_long if result else ctypes.c_void_p
        kinds = (ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)),
                 ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p), ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p),
                 ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, first, ctypes.c_void_p))
        self.funcs = [k(f) for k, f in zip(kinds, (self._query, self._add, self._rel, self._invoke))]
        self.table = (ctypes.c_void_p * 4)(*[ctypes.cast(f, ctypes.c_void_p).value for f in self.funcs])
        self.obj = ctypes.c_void_p(ctypes.addressof(self.table))
        self.ptr = ctypes.addressof(self.obj)
        _Handler.alive[self.ptr] = self

    def _query(self, this, iid, out):
        if not out:
            return E_POINTER
        if ctypes.string_at(iid, 16) in self.iids:
            self.count += 1
            out[0] = self.ptr
            return S_OK
        out[0] = None
        return E_NOINTERFACE

    def _add(self, this):
        self.count += 1
        return self.count

    def _rel(self, this):
        self.count -= 1                                  # l'objet lui-meme reste en memoire (quelques octets)
        return max(0, self.count)

    def _invoke(self, this, first, second):
        try:
            self.fn(first, second)
        except Exception:
            import traceback
            log_exception(traceback.format_exc())
        return S_OK


class WebView:
    """Page web posee sur une fenetre Windows (hwnd). La creation se fait en arriere-plan :
    on_error(texte) est appele si elle echoue, on_message(texte) pour chaque message de la page."""

    def __init__(self, hwnd, data_dir, host, folder, page, size, on_message, on_error, on_link):
        self.hwnd, self.host, self.folder, self.page = hwnd, host, folder, page
        self.size = size
        self.on_message, self.on_error, self.on_link = on_message, on_error, on_link
        self.closed = False
        self._tokens = []                                # (numero de la fonction pour se desabonner, jeton)
        self.env = self.controller = self.web = None
        self._done = _Handler(IID_ENV_DONE, self._env_ready, result=True)
        _check(_loader().CreateCoreWebView2EnvironmentWithOptions(None, data_dir, None, self._done.ptr), "WebView2")

    def _guard(self, fn):
        try:
            fn()
        except WebViewError as e:
            self.close()
            self.on_error(str(e))

    def _env_ready(self, code, env):
        if not self.closed:
            self._guard(lambda: self._make_controller(code, env))

    def _make_controller(self, code, env):
        _check(code, "WebView2")
        _call(env, 1)
        self.env = env
        self._done2 = _Handler(IID_CONTROLLER_DONE, self._controller_ready, result=True)
        _check(_call(env, 3, (ctypes.c_void_p, ctypes.c_void_p), self.hwnd, self._done2.ptr), "WebView2")

    def _controller_ready(self, code, controller):
        if self.closed:                                  # ferme pendant la creation
            if controller:
                _call(controller, 24)
            return
        self._guard(lambda: self._open_page(code, controller))

    def _open_page(self, code, controller):
        _check(code, "WebView2")
        _call(controller, 1)
        self.controller = controller
        web = ctypes.c_void_p()
        _check(_call(controller, 25, (ctypes.POINTER(ctypes.c_void_p),), ctypes.byref(web)), "WebView2")
        self.web = web.value
        self.resize(*self.size)
        event = (ctypes.c_void_p, ctypes.POINTER(ctypes.c_longlong))
        self._msg = _Handler(IID_MESSAGE, self._message)
        self._subscribe(34, event, self._msg)
        self._link = _Handler(IID_NEW_WINDOW, self._new_window)
        self._subscribe(44, event, self._link)
        # la page vient d'un dossier local, mais avec une vraie adresse https : le lecteur de Twitch la demande
        web3 = ctypes.c_void_p()
        iid = ctypes.create_string_buffer(uuid.UUID(IID_WEBVIEW_3).bytes_le, 16)
        _check(_call(self.web, 0, (ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)), ctypes.addressof(iid),
                     ctypes.byref(web3)), "WebView2")
        try:
            _check(_call(web3.value, 71, (ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_int),
                         self.host, self.folder, 2), "WebView2")
        finally:
            _release(web3.value)
        _check(_call(self.web, 5, (ctypes.c_wchar_p,), "https://%s/%s" % (self.host, self.page)), "WebView2")

    def _subscribe(self, index, types, handler):
        token = ctypes.c_longlong()
        _check(_call(self.web, index, types, handler.ptr, ctypes.byref(token)), "WebView2")
        self._tokens.append((index + 1, token.value))

    def _message(self, sender, args):
        out = ctypes.c_void_p()
        if not self.closed and _call(args, 5, (ctypes.POINTER(ctypes.c_void_p),), ctypes.byref(out)) == S_OK:
            self.on_message(_take_string(out))

    def _new_window(self, sender, args):
        _call(args, 6, (ctypes.c_int,), 1)               # pas de fenetre Edge en plus : le navigateur habituel
        out = ctypes.c_void_p()
        if _call(args, 3, (ctypes.POINTER(ctypes.c_void_p),), ctypes.byref(out)) == S_OK:
            url = _take_string(out)
            if not self.closed and url.startswith("https://"):
                self.on_link(url)

    def resize(self, w, h):
        """Taille en pixels de l'ecran."""
        self.size = (w, h)
        if self.controller:
            _call(self.controller, 6, (RECT,), RECT(0, 0, int(w), int(h)))

    def set_parent(self, hwnd):
        self.hwnd = hwnd
        if self.controller:
            _call(self.controller, 22, (ctypes.c_void_p,), hwnd)

    def set_visible(self, on):
        if self.controller:
            _call(self.controller, 4, (ctypes.c_int,), int(bool(on)))

    def close(self):
        """Arrete la page : plus de video recue, plus de travail pour le PC."""
        self.closed = True
        if self.web:
            for index, token in self._tokens:
                _call(self.web, index, (ctypes.c_longlong,), token)
        if self.controller:
            _call(self.controller, 24)
        for p in (self.web, self.controller, self.env):
            _release(p)
        self.web = self.controller = self.env = None
