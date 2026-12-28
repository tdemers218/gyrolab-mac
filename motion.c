// Bluetooth Switch HID monitor. Never claim exclusive access.
#include <IOKit/hid/IOHIDManager.h>
#include <time.h>
#include <string.h>
#include <signal.h>
#include <unistd.h>

static uint8_t buf[512];
static volatile sig_atomic_t done;
static int full, motion;
static void stop(int sig) { done = 1; }

static void report(void *ctx, IOReturn err, void *sender, IOHIDReportType type,
                   uint32_t id, uint8_t *bytes, CFIndex len) {
    if (err || id != 0x30 || len != 49 || bytes[0] != 0x30) return;
    full = 1;
    for (int i=13; i<49; ++i) motion |= bytes[i];
    uint64_t now = clock_gettime_nsec_np(CLOCK_MONOTONIC);
    uint8_t packet[57];
    memcpy(packet, &now, 8);
    memcpy(packet+8, bytes, 49);
    if (write(STDOUT_FILENO, packet, sizeof packet) != sizeof packet) done = 1;
}

int main(int argc, char **argv) {
 int nav = argc > 1 && !strcmp(argv[1], "--nav");
 signal(SIGTERM, stop);
 signal(SIGPIPE, SIG_IGN);
 int values[]={0x057e,0x2009,1,5};
 CFStringRef keys[]={CFSTR("VendorID"),CFSTR("ProductID"),CFSTR("PrimaryUsagePage"),CFSTR("PrimaryUsage")};
 IOHIDManagerRef m=IOHIDManagerCreate(NULL,0);
 CFMutableDictionaryRef match=CFDictionaryCreateMutable(NULL,0,&kCFTypeDictionaryKeyCallBacks,&kCFTypeDictionaryValueCallBacks);
 for(int i=0;i<4;i++){CFNumberRef v=CFNumberCreate(NULL,kCFNumberIntType,&values[i]);CFDictionarySetValue(match,keys[i],v);CFRelease(v);}
 IOHIDManagerSetDeviceMatching(m,match);
 CFSetRef s=IOHIDManagerCopyDevices(m);
 if(!s||CFSetGetCount(s)!=1){return 3;}
 IOHIDDeviceRef d;CFSetGetValues(s,(const void**)&d);

 CFTypeRef bus = IOHIDDeviceGetProperty(d, CFSTR("Transport"));
 if (!bus || !CFEqual(bus, CFSTR("Bluetooth"))) return 3;
 if (IOHIDDeviceOpen(d,0)) return 4;
 IOHIDDeviceRegisterInputReportCallback(d,buf,sizeof buf,report,NULL);
 IOHIDDeviceScheduleWithRunLoop(d,CFRunLoopGetCurrent(),kCFRunLoopDefaultMode);
 CFRunLoopRunInMode(kCFRunLoopDefaultMode,.20,false);
 if (nav ? !full : !motion) {
     // Only initialize the tested Ultimate 2C. Other models are passive.
     CFTypeRef name = IOHIDDeviceGetProperty(d,CFSTR("Product"));
     if (!name || !CFEqual(name,CFSTR("Blue"))) return 5;
     for (int i=nav ? 1 : 0; i<(full ? 1 : 2) && !done; i++) {
         uint8_t out[49]={1,i,0,1,64,64,0,1,64,64,i?3:64,i?48:1};
         if (IOHIDDeviceSetReport(d,kIOHIDReportTypeOutput,1,out,sizeof out)) return 6;
         CFRunLoopRunInMode(kCFRunLoopDefaultMode,.12,false);
     }
 }
 while (!done && getppid()!=1)
     CFRunLoopRunInMode(kCFRunLoopDefaultMode,.10,false);
 IOHIDDeviceUnscheduleFromRunLoop(d,CFRunLoopGetCurrent(),kCFRunLoopDefaultMode);
 IOHIDDeviceClose(d,0);
 return 0;
}
