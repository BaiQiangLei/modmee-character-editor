"""The sign-in window says which site is open (0.42.5, #116).

Every https page may open in that window, because "Sign in with ..." leads to other sites. Up to 0.42.4 its title said "Sign in to
Sketchfab" on all of them. The real windowTitle() of models/websession.cpp is asked here for real and for misleading addresses;
that it is called at every change of the address and that no page is refused because of it is read in the same file.
"""
from pathlib import Path
import os
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
src = root / "source/src"
text = (src / "models/websession.cpp").read_text()
known = "windowTitle(" in (src / "models/websession.hpp").read_text()
main = r"""
#include "models/websession.hpp"
#include <cstdio>
namespace web = mgs::models::web;
""" + ("" if known else """
namespace mgs::models::web { std::wstring windowTitle(const std::wstring&, const std::wstring&) { return L"Sign in to Sketchfab - Modmee"; } }
""") + r"""
int fails = 0;
const std::wstring site = L"https://sketchfab.com";
void title(const std::wstring& uri, const std::wstring& want, const std::wstring& origin = site)
{
    const auto got = web::windowTitle(uri, origin);
    if (got == want) { std::printf("PASS %ls\n", got.c_str()); return; }
    ++fails;
    std::printf("FAIL %ls\n     says  %ls\n     wants %ls\n", uri.c_str(), got.c_str(), want.c_str());
}
void open(const std::wstring& uri)
{
    if (web::navigationAllowed(uri, site)) { std::printf("PASS still opens: %ls\n", uri.c_str()); return; }
    ++fails;
    std::printf("FAIL no longer opens: %ls\n", uri.c_str());
}
int main()
{
    const std::wstring own = L" - Sign in to Sketchfab - Modmee", other = L" - this is not Sketchfab's own page - Modmee";
    // the site itself
    title(L"https://sketchfab.com/login", L"sketchfab.com" + own);
    title(L"https://sketchfab.com", L"sketchfab.com" + own);
    title(L"https://SketchFab.com/login?next=/", L"sketchfab.com" + own);
    title(L"https://www.sketchfab.com/#top", L"www.sketchfab.com" + own);
    // the services its page and Epic Games' page lead on to: by their address, there is no list of them in the program (0.42.6)
    title(L"https://www.epicgames.com/id/login?redirectUrl=https%3A%2F%2Fsketchfab.com", L"www.epicgames.com" + other);
    title(L"https://accounts.google.com/o/oauth2/v2/auth?client_id=1", L"accounts.google.com" + other);
    title(L"https://appleid.apple.com/auth/authorize", L"appleid.apple.com" + other);
    title(L"https://www.facebook.com/v18.0/dialog/oauth", L"www.facebook.com" + other);
    title(L"https://x.com/i/oauth2/authorize", L"x.com" + other);
    title(L"https://api.twitter.com/oauth/authenticate", L"api.twitter.com" + other);
    title(L"https://login.live.com/oauth20_authorize.srf", L"login.live.com" + other);
    title(L"https://account.xbox.com/", L"account.xbox.com" + other);
    // neither: said plainly, and never by a name that only looks right
    title(L"https://example.org/", L"example.org" + other);
    title(L"https://sketchfab.com.example.org/login", L"sketchfab.com.example.org" + other);
    title(L"https://notsketchfab.com/login", L"notsketchfab.com" + other);
    title(L"https://sketchfab-login.com/", L"sketchfab-login.com" + other);
    title(L"https://accounts-google.com/", L"accounts-google.com" + other);
    title(L"https://sketchfab.com@example.org/login", L"example.org" + other);
    title(L"https://sketchfab.com:pass" L"@example.org:8443/x", L"example.org:8443" + other);
    title(L"https://example.org?https://sketchfab.com/", L"example.org" + other);
    title(L"https://example.org#@sketchfab.com", L"example.org" + other);
    title(L"https://example.org\\@sketchfab.com/", L"example.org" + other);
    title(L"https://sketchfab.com:8443/login", L"sketchfab.com:8443" + other);
    title(L"https://xn--sketchfb-9za.com/", L"xn--sketchfb-9za.com" + other);
    title(L"https://.sketchfab.com/", L".sketchfab.com" + other);
    title(L"https://com/", L"com" + other);
    // a long name is cut at its beginning: the end says whose it is
    const std::wstring deep = L"https://sketchfab.com." + std::wstring(80, L'a') + L".example.org/login";
    title(deep, L"..." + std::wstring(57 - 12, L'a') + L".example.org" + other);
    // nothing open yet: the title the window is made with
    title(L"", L"Sign in to Sketchfab - Modmee");
    title(L"about:blank", L"Sign in to Sketchfab - Modmee");
    // an address without a name that can be read is never called Sketchfab
    for (const wchar_t* none : {L"https://", L"https:///x", L"nonsense", L"https://ex\u00e4mple.org/", L"https://a b/"})
        title(none, L"(no site name)" + other);
    // the tests' own site is the site of the tests
    title(L"http://127.0.0.1:5555/login", L"127.0.0.1:5555" + own, L"http://127.0.0.1:5555");
    title(L"http://127.0.0.1:5556/login", L"127.0.0.1:5556" + other, L"http://127.0.0.1:5555");
    // nobody is locked out: a page with any title still opens
    for (const wchar_t* page : {L"https://example.org/sso", L"https://login.company.example/saml", L"https://accounts.google.com/o/x", L"https://sketchfab.com/login"})
        open(page);
    std::printf("%d failed\n", fails);
    return fails != 0;
}
"""
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    (tmp / "main.cpp").write_text(main)
    subprocess.run([os.environ.get("CXX", "clang++"), "-std=c++20", "-O0", "-fsanitize=address,undefined", "-fno-sanitize-recover=all",
                    "-I" + str(src), str(tmp / "main.cpp"), str(src / "models/websession.cpp"), "-o", str(tmp / "title")], cwd=root, check=True)
    subprocess.run([str(tmp / "title")], cwd=tmp, check=True)

# The Windows half: the title is set in both events that report another page, from the address the window itself reports
# (get_Source), not from the one a link asked for.
window = text[text.index("struct Browser"):]
for event in ("add_SourceChanged", "add_NavigationCompleted"):
    body = window[window.index(event):]
    body = body[:body.index(".Get()")]
    assert "name();" in body, f"{event}: the title does not follow the page"
name = window[window.index("void name()"):]
name = name[:name.index("\n    }\n")]
assert "SetWindowTextW(hwnd, windowTitle(source(), o.origin).c_str())" in name and "o.named" in name
starting = window[window.index("add_NavigationStarting"):window.index("add_NavigationCompleted")]
assert "navigationAllowed(u.p, o.origin)" in starting and "windowTitle" not in starting, "the title must not decide what opens"
online = (src / "models/windows.cpp").read_text()
assert 'login(job,get("--title")!="plain")' in online and "o.named=named;" in online, "clear_words=0 does not reach the window"
# No list of other sites' names in the program: a scanner that goes by likeness takes that for a password thief (GUESS).
assert not [w for w in ("google.com", "epicgames.com", "steamcommunity.com", "playstation.com") if f'"{w}"' in text], "the window knows other sites by name"
print("PASS the title follows every change of the page, from the address the window reports, and refuses none")
