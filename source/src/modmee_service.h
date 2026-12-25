/* Modmee for other mods: how a person looks, as a block of bytes. Plain C, no library, the same file on both sides.
 *
 * Modmee puts the address of the table below, as hexadecimal text, into the environment variable MODMEE_SERVICE of the game's
 * process. The memory stays where it is as long as the game runs, also while Modmee's core is loaded again; then `life` is 0 and
 * every function pointer is null, and afterwards `life` has a new number: tickets and numbers from before are void.
 *
 * Everything is called on the game's script thread (inside a VISE tick), never from another thread. No function throws, waits or
 * keeps a pointer it was given. A person is the game's 16 byte handle as two numbers. Answers: 1 yes, 0 no, less than 0 why not.
 *
 * The bytes of a look belong to Modmee: another version may read them, nobody else needs to understand them. They come from
 * clips, so from strangers: Modmee checks every length and number in them before it uses anything.
 *
 * This file may be copied into any mod, under the MIT licence as well as Modmee's own.
 */
#ifndef MODMEE_SERVICE_H
#define MODMEE_SERVICE_H
#include <stdint.h>

#define MODMEE_SERVICE_ENV "MODMEE_SERVICE"
#define MODMEE_SERVICE_MAGIC 0x3153454D444F4DULL /* "MODMES1" */
#define MODMEE_SERVICE_VERSION 1u
#define MODMEE_SERVICE_LOOK_BYTES (4u << 20) /* no look is bigger */

#ifdef __cplusplus
extern "C" {
#endif

enum {
    MODMEE_NO_PERSON = -1,  /* nobody there */
    MODMEE_ROOM = -2,       /* OUT is too small: *need says how much */
    MODMEE_BAD = -3,        /* these bytes are no look, or damaged */
    MODMEE_NOT_NOW = -4,    /* ask again later (loading, the editor F5 is busy with this person) */
    MODMEE_REFUSED = -5,    /* the adult check says no */
    MODMEE_OTHER = -6
};
enum { MODMEE_WAITING = 0, MODMEE_DONE = 1 };

typedef struct modmee_service_v1 {
    uint64_t magic;
    uint32_t size;                 /* of the table as Modmee has it: a function behind it is not there */
    uint32_t version;
    volatile uint32_t life;
    uint32_t reserved;

    /* 0: Modmee did nothing to this person. Else a number that changes whenever the look does (cheap: ask it often). */
    uint32_t(__cdecl *look_number)(uint64_t h0, uint64_t h1);
    /* Everything Modmee did to this person. Returns 1, or a number below 0. With room 0 only *need is set. */
    int32_t(__cdecl *look_read)(uint64_t h0, uint64_t h1, void *out, uint32_t room, uint32_t *need);
    /* Puts a look on a person the caller made. Returns a ticket (0: refused); Modmee does the work over its next ticks. */
    uint32_t(__cdecl *look_put)(uint64_t h0, uint64_t h1, const void *look, uint32_t size);
    /* MODMEE_WAITING, MODMEE_DONE or a number below 0; WHY gets a short sentence for the player (may be null). */
    int32_t(__cdecl *look_state)(uint32_t ticket, char *why, uint32_t room);
    /* The caller is about to take this person away. */
    void(__cdecl *let_go)(uint64_t h0, uint64_t h1);
    /* These people move by the caller's recording: no poses, walking styles or faces from Modmee on them. The whole list, each
       time it changes; count 0: none any more. Shapes (body, height, face) stay. */
    void(__cdecl *poses_are_mine)(const uint64_t *handles, uint32_t count);
    /* The adult check: may this model be played here? 1 yes; 0 no, and WHY says it for the player. Ask before every recast. */
    int32_t(__cdecl *may_cast)(uint64_t model, char *why, uint32_t room);
    /* Names of saved looks (kind 0), imported characters (kind 1) and the game's own people (kind 2), one after the other. 0: there
       is none with that number. */
    int32_t(__cdecl *list)(uint32_t kind, uint32_t index, char *name, uint32_t room);
    /* The look behind such a name, and the model it is for. As look_read; kind 2 has a model only, and *need is 0. */
    int32_t(__cdecl *list_look)(uint32_t kind, const char *name, uint64_t *model, void *out, uint32_t room, uint32_t *need);

    /* A new person as this model has them, also a second Jason or Lucia, whom the game's own way refuses. YAW in degrees. Returns a
       ticket (0: refused). They belong to the caller, who takes them away with person_unmake, in the same script. */
    uint32_t(__cdecl *person_make)(uint64_t model, float x, float y, float z, float yaw);
    /* MODMEE_WAITING, MODMEE_DONE (h[0], h[1]: the handle) or a number below 0. */
    int32_t(__cdecl *person_made)(uint32_t ticket, uint64_t *h, char *why, uint32_t room);
    /* 1: gone. 0: that is nobody person_make made. */
    int32_t(__cdecl *person_unmake)(uint64_t h0, uint64_t h1);
    /* The caller has just set this person's place or direction: the game builds the body anew with its own size, Modmee puts the
       one of the look back at once. May be called for everybody, every time. */
    void(__cdecl *moved)(uint64_t h0, uint64_t h1);
} modmee_service_v1;

#ifdef __cplusplus
}
#endif
#endif
