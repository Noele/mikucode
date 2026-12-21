echo "Installing llama-cpp ..."
git clone https://github.com/ggml-org/llama.cpp
cd llama.cpp
cmake -B build -DGGML_CUDA=ON   # or GGML_METAL=ON, or nothing for plain CPU
cmake --build build --config Release -j2 # J2 to stop the compiler from nuking your pc increase for yolo-mode
echo "llama-cpp built"
