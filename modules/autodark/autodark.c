#include <CoreFoundation/CoreFoundation.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

typedef struct __IOHIDEvent *IOHIDEventRef;
typedef struct __IOHIDServiceClient *IOHIDServiceClientRef;
typedef struct __IOHIDEventSystemClient *IOHIDEventSystemClientRef;

IOHIDEventSystemClientRef IOHIDEventSystemClientCreate(CFAllocatorRef);
int IOHIDEventSystemClientSetMatching(IOHIDEventSystemClientRef, CFDictionaryRef);
CFArrayRef IOHIDEventSystemClientCopyServices(IOHIDEventSystemClientRef);
IOHIDEventRef IOHIDServiceClientCopyEvent(IOHIDServiceClientRef, int64_t, int32_t, int64_t);
double IOHIDEventGetFloatValue(IOHIDEventRef, int32_t);

enum { ALS_EVENT = 12 };

static CFNumberRef num(int v) { return CFNumberCreate(NULL, kCFNumberIntType, &v); }

static IOHIDServiceClientRef find_sensor(void) {
    IOHIDEventSystemClientRef client = IOHIDEventSystemClientCreate(kCFAllocatorDefault);
    if (!client) return NULL;
    const void *keys[] = { CFSTR("PrimaryUsagePage"), CFSTR("PrimaryUsage") };
    const void *vals[] = { num(0xff00), num(4) };
    CFDictionaryRef match = CFDictionaryCreate(NULL, keys, vals, 2, &kCFTypeDictionaryKeyCallBacks, &kCFTypeDictionaryValueCallBacks);
    IOHIDEventSystemClientSetMatching(client, match);
    CFArrayRef services = IOHIDEventSystemClientCopyServices(client);
    if (!services || CFArrayGetCount(services) == 0) return NULL;
    return (IOHIDServiceClientRef)CFRetain(CFArrayGetValueAtIndex(services, 0));
}

static int read_lux(IOHIDServiceClientRef s, double *out) {
    IOHIDEventRef ev = IOHIDServiceClientCopyEvent(s, ALS_EVENT, 0, 0);
    if (!ev) return 0;
    *out = IOHIDEventGetFloatValue(ev, ALS_EVENT << 16);
    CFRelease(ev);
    return 1;
}

static int is_dark(void) {
    CFPreferencesAppSynchronize(kCFPreferencesAnyApplication);
    CFPropertyListRef v = CFPreferencesCopyAppValue(CFSTR("AppleInterfaceStyle"), kCFPreferencesAnyApplication);
    int dark = v && CFGetTypeID(v) == CFStringGetTypeID() && CFStringCompare(v, CFSTR("Dark"), 0) == kCFCompareEqualTo;
    if (v) CFRelease(v);
    return dark;
}

static void set_dark(int dark) {
    char cmd[200];
    snprintf(cmd, sizeof cmd, "osascript -e 'tell application \"System Events\" to tell appearance preferences to set dark mode to %s'", dark ? "true" : "false");
    system(cmd);
}

static void usage(const char *argv0) {
    fprintf(stderr, "usage: %s [-d dark_below_lux] [-l light_above_lux] [-i interval_sec] [-c confirm_samples] [-n]\n", argv0);
    exit(2);
}

int main(int argc, char **argv) {
    double dark_below = 15, light_above = 40;
    double interval = 0.5;
    int confirm = 2, dry = 0, opt;
    while ((opt = getopt(argc, argv, "d:l:i:c:n")) != -1) {
        switch (opt) {
            case 'd': dark_below = atof(optarg); break;
            case 'l': light_above = atof(optarg); break;
            case 'i': interval = atof(optarg); break;
            case 'c': confirm = atoi(optarg); break;
            case 'n': dry = 1; break;
            default: usage(argv[0]);
        }
    }
    if (dark_below >= light_above || interval <= 0 || confirm < 1) usage(argv[0]);
    setvbuf(stdout, NULL, _IOLBF, 0);

    IOHIDServiceClientRef sensor = find_sensor();
    if (!sensor) { fprintf(stderr, "no ambient light sensor found\n"); return 1; }

    int streak = 0;
    for (;;) {
        double lux;
        if (read_lux(sensor, &lux)) {
            int dark = is_dark();
            int want = lux < dark_below ? 1 : lux > light_above ? 0 : dark;
            streak = want != dark ? streak + 1 : 0;
            if (dry) printf("lux=%.1f mode=%s want=%s streak=%d\n", lux, dark ? "dark" : "light", want ? "dark" : "light", streak);
            if (streak >= confirm) {
                printf("lux=%.1f -> %s\n", lux, want ? "dark" : "light");
                if (!dry) set_dark(want);
                streak = 0;
            }
        }
        usleep((useconds_t)(interval * 1e6));
    }
}
