#pragma once
#include <atomic>
#include <chrono>
#include <condition_variable>
#include <deque>
#include <functional>
#include <memory>
#include <mutex>
#include <thread>
#include <utility>
#include <vector>

namespace modmee {
// Questions about the player's own folders and drives (0.42.5). A drive that is asleep, a network that is gone or a virus
// scanner can take seconds to answer, or never answer. FileLane does its jobs one after the other, so one such question
// would hold up everything behind it: here every question that is on its way has a thread of its own. As with FileLane a
// job touches only what it was given, never the game, and hands its answer over in an object both sides hold.
class Asker {
    struct Shared {
        std::mutex mx;
        std::condition_variable wake, rest;
        std::deque<std::function<void()>> jobs;
        size_t idle=0;
        bool closing=false;
    };
    struct Thread {
        std::thread thread;
        std::shared_ptr<std::atomic<bool>> over;
    };
    std::shared_ptr<Shared> all=std::make_shared<Shared>();  // (a thread that is left behind still holds it)
    std::vector<Thread> threads;
    void (*const start)();

    static void run(std::shared_ptr<Shared> s, std::shared_ptr<std::atomic<bool>> over, void (*start)()) {
        if (start) start();
        std::unique_lock lock(s->mx);
        for (;;) {
            ++s->idle;
            s->wake.wait(lock,[&]{ return s->closing || !s->jobs.empty(); });
            --s->idle;
            if (s->closing) break;
            auto job=std::move(s->jobs.front());
            s->jobs.pop_front();
            lock.unlock();
            try { job(); } catch (...) { /* its answer says that there is none */ }
            job=nullptr;
            lock.lock();
        }
        *over=true;
        s->rest.notify_all();
    }
public:
    static constexpr size_t MOST=16;  // so many questions without an answer at a time; later ones wait for a thread
    // at_start runs once on each thread (its priority).
    explicit Asker(void (*at_start)()=nullptr) : start(at_start) {}
    Asker(const Asker&)=delete;
    Asker& operator=(const Asker&)=delete;

    // False: there is no thread, and there will be none. The caller asks by itself then.
    bool give(std::function<void()> job) {
        std::lock_guard lock(all->mx);
        if (all->closing) return false;
        try { all->jobs.push_back(std::move(job)); } catch (...) { return false; }
        if (all->jobs.size()>all->idle && threads.size()<MOST) {
            try {
                threads.reserve(threads.size()+1);
                auto over=std::make_shared<std::atomic<bool>>(false);
                std::thread made(run,all,over,start);
                threads.push_back({std::move(made),std::move(over)});
            } catch (...) {
                if (threads.empty()) { all->jobs.pop_back(); return false; }
            }
        }
        all->wake.notify_one();
        return true;
    }
    // Before the code of the jobs goes away. What waits is dropped. give_up(thread) asks Windows to end the call a thread
    // hangs in. Whoever has not come back after `most` is left behind: stay() keeps the code in memory for them. Never
    // waits longer than `most`. Returns how many were left behind.
    template <class GiveUp, class Stay> size_t stop(std::chrono::milliseconds most, GiveUp give_up, Stay stay) {
        std::deque<std::function<void()>> dropped;
        {
            std::lock_guard lock(all->mx);
            all->closing=true;
            dropped.swap(all->jobs);
        }
        all->wake.notify_all();
        dropped.clear();
        const auto end=std::chrono::steady_clock::now()+most;
        const auto gone=[&]{
            for (const auto& t : threads) if (!*t.over) return false;
            return true;
        };
        for (;;) {
            for (auto& t : threads) if (!*t.over) give_up(t.thread.native_handle());
            std::unique_lock lock(all->mx);
            if (all->rest.wait_until(lock,std::min(end,std::chrono::steady_clock::now()+std::chrono::milliseconds(20)),gone)) break;
            if (std::chrono::steady_clock::now()>=end) break;
        }
        size_t left=0;
        for (auto& t : threads) {
            if (*t.over) { t.thread.join(); continue; }
            if (!left++) stay();
            t.thread.detach();
        }
        threads.clear();
        all=std::make_shared<Shared>();
        all->closing=true;
        return left;
    }
};
}
