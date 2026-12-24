baseline/decoder.so: baseline/decoder.c
	$(CC) $(CPPFLAGS) -O2 -Wall -Wextra -fPIC -shared $< -o $@ $(LDFLAGS) -ljpeg
