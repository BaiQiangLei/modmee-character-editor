# SPDX-License-Identifier: GPL-3.0-or-later
"""Files that end too early: an empty .ply, and a line `credit` with nothing behind it in the converter's own answer.

Both are met with the sentence that is meant for them (or are simply read): no message of the C++ library, no step beside
the data."""
import pathlib, subprocess, sys, tempfile

SRC = pathlib.Path(__file__).resolve().parents[1] / 'source' / 'src'
CODE = r'''
#include "garment_studio/gs_pipeline.hpp"
#include <cstdio>
#include <fstream>
using namespace mgs;
static int bad = 0;
static void check(bool ok, const std::string& what, const std::string& got)
{
    printf("%s %s: %s\n", ok ? "ok  " : "BAD ", what.c_str(), got.c_str());
    fflush(stdout);
    bad += !ok;
}
template <class F> static std::string said(F&& f)
{
    try {
        return "read '" + f() + "'";
    } catch (const Error& e) {
        return std::string("said ") + e.what();
    } catch (const std::exception& e) {
        return std::string("library: ") + e.what();
    }
}
int main(int, char** argv)
{
    const fs::path folder = argv[1];
    const auto answer = [](const std::string& credit) {
        return said([&] {
            return pipe::parse_inspect(std::string(pipe::INSPECT_TITLE) + "\nsource_sha256 " + std::string(64, 'a') + "\n" + credit + "part 0 3 ff0000 0 0 0 shirt\nend\n").credit;
        });
    };
    for (const auto& [line, want] : std::initializer_list<std::pair<std::string, std::string>>{
             {"", "read ''"}, {"credit A name\n", "read 'A name'"}, {"credit\n", "read ''"}, {"credit \n", "read ''"}})
        check(answer(line) == want, "the answer with '" + line.substr(0, line.size() - !line.empty()) + "'", answer(line));
    for (const auto& [name, text] : std::initializer_list<std::pair<std::string, std::string>>{
             {"cut.ply", "ply\nformat ascii 1.0\nelement vertex 3\nprop"}, {"one.ply", "p"}, {"empty.ply", ""}}) {
        std::ofstream(folder / name, std::ios::binary) << text;
        const std::string got = said([&] { return src::read_ply(folder / name, Job{}).format; });
        check(got == "said the PLY has no complete header", name, got);
    }
    return bad != 0;
}
'''


def main():
    with tempfile.TemporaryDirectory(prefix='modmee-short-files-') as folder:
        at = pathlib.Path(folder)
        (at / 't.cpp').write_text(CODE, encoding='utf-8')
        subprocess.run(['clang++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-I', str(SRC),
                        str(at / 't.cpp'), '-o', str(at / 't')], check=True)
        got = subprocess.run([str(at / 't'), str(at)], capture_output=True, text=True, errors='replace', timeout=120)
        print(got.stdout + got.stderr[:2000], end='')
        if got.returncode:
            sys.exit('short files: FAILED')
    print('short files: ok')


if __name__ == '__main__':
    main()
