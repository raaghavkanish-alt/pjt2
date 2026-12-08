with open("test_samples.h", "r") as f:
    text = f.read()

target = "const int8_t test_inputs[4][1024] = {"
replacement = "const int8_t test_inputs[4][1024] __attribute__((section(\".test_vectors\"))) = {"

if target in text:
    text = text.replace(target, replacement, 1)
    with open("test_samples.h", "w") as f:
        f.write(text)
    print("Successfully patched test_samples.h")
else:
    print("Target string not found or already patched")
