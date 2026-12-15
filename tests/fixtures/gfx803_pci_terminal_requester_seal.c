#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
typedef uint32_t u32;
struct pci_bus { int segment; unsigned int number; };
#define PCI_COMMAND 4
#define PCI_COMMAND_MASTER 4
#define PCI_DEVID(bus, devfn) (((bus) << 8) | (devfn))
static int pci_domain_nr(struct pci_bus *bus) { return bus->segment; }
static bool iommu_terminal_requester_sealed(int segment, unsigned int rid)
{
    return segment == 1 && rid == PCI_DEVID(3, 8);
}
#include "leaf.inc"
int main(void)
{
    struct pci_bus bus;
    unsigned long count = 0;
    for (int segment=0; segment<2; ++segment)
    for (unsigned int nr=3; nr<5; ++nr)
    for (unsigned int devfn=8; devfn<10; ++devfn)
    for (int pos=0; pos<8; ++pos)
    for (u32 value=0; value<65536; ++value) {
        bus.segment=segment; bus.number=nr;
        bool expected = segment==1 && nr==3 && devfn==8 && pos==4 && ((value >> 2) & 1);
        assert(pci_terminal_master_write_blocked(&bus,devfn,pos,value)==expected);
        ++count;
    }
    bus.segment=1; bus.number=3;
    assert(pci_terminal_master_write_blocked(&bus,8,4,0xffffffffu));
    assert(!pci_terminal_master_write_blocked(&bus,8,4,0xffff0000u));
    printf("%lu predicate controls plus two dword controls passed\n",count);
}
