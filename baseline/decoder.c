/* Probe a JPEG prefix without synthesizing an end marker at EOF.
 * Returns -1 for invalid input, 0 for suspended decoding or the exact
 * number of bytes consumed through the end marker. */
#include <stdio.h>
#include <setjmp.h>
#include <jpeglib.h>

struct errors {
    struct jpeg_error_mgr base;
    jmp_buf fail;
};

static void reject(j_common_ptr info) {
    longjmp(((struct errors *)info->err)->fail, 1);
}

static void message(j_common_ptr info, int level) {
    if (level < 0) reject(info);
}

static boolean suspend_input(j_decompress_ptr info) {
    (void)info;
    return FALSE;
}

/* jpeg_mem_src's skip callback assumes the default synthetic EOI. */
static void skip(j_decompress_ptr info, long count) {
    if (count <= 0) return;
    if ((size_t)count > info->src->bytes_in_buffer)
        longjmp(((struct errors *)info->err)->fail, 2);
    info->src->next_input_byte += count;
    info->src->bytes_in_buffer -= count;
}

static long probe(struct jpeg_decompress_struct *info, struct errors *errors,
                  const unsigned char *data, unsigned long size, double *seam) {
    int code = setjmp(errors->fail);
    if (code) return code == 2 ? 0 : -1;
    jpeg_create_decompress(info);
    jpeg_mem_src(info, data, size);
    info->src->fill_input_buffer = suspend_input;
    info->src->skip_input_data = skip;
    if (jpeg_read_header(info, TRUE) == JPEG_SUSPENDED) return 0;
    if (info->progressive_mode || info->arith_code ||
        (double)info->image_width * info->image_height > 16000000)
        return -1;
    /* Decode one sample per 8x8 block. Compare row means in YCbCr so
       shifts in the DC predictor are visible even in low-texture areas. */
    info->scale_num = 1;
    info->scale_denom = 8;
    if (info->jpeg_color_space == JCS_YCbCr) info->out_color_space = JCS_YCbCr;
    if (!jpeg_start_decompress(info)) return 0;
    int channels = info->output_components;
    if (channels < 1 || channels > 4) return -1;
    JSAMPARRAY row = (*info->mem->alloc_sarray)((j_common_ptr)info, JPOOL_IMAGE,
                                               info->output_width * channels, 1);
    double prev[4] = {0};
    while (info->output_scanline < info->output_height) {
        if (!jpeg_read_scanlines(info, row, 1)) return 0;
        double mean[4] = {0};
        for (unsigned x = 0; x < info->output_width; ++x)
            for (int c = 0; c < channels; ++c)
                mean[c] += row[0][x * channels + c];
        double delta = 0;
        for (int c = 0; c < channels; ++c) {
            mean[c] /= info->output_width;
            double diff = mean[c] - prev[c];
            delta += diff < 0 ? -diff : diff;
            prev[c] = mean[c];
        }
        if (info->output_scanline > 1 && delta > *seam) *seam = delta;
    }
    if (!jpeg_finish_decompress(info)) return 0;
    return (long)(size - info->src->bytes_in_buffer);
}

long inspect_prefix(const unsigned char *data, unsigned long size, double *seam) {
    struct jpeg_decompress_struct info = {0};
    struct errors errors;
    info.err = jpeg_std_error(&errors.base);
    errors.base.error_exit = reject;
    errors.base.emit_message = message;
    long result = probe(&info, &errors, data, size, seam);
    jpeg_destroy_decompress(&info);
    return result;
}

/* JPEG block boundaries are eight rows apart. A swap can leave the entropy
 * stream valid but introduce a horizontal break. Subtract the local texture
 * level, estimated from row pairs two pixels above and below the boundary. */
static double row_change(const unsigned char *row, size_t stride) {
    double total = 0;
    for (size_t x = 0; x < stride; ++x) {
        int change = (int)row[x] - row[stride + x];
        total += change < 0 ? -change : change;
    }
    return total / stride;
}

void block_edge_profile(const unsigned char *rgb, size_t width, size_t height,
                 double *edges) {
    const size_t stride = 3 * width;
    edges[0] = edges[1] = edges[2] = edges[3] = 0;
    for (size_t y = 8; y + 2 < height; y += 8) {
        const unsigned char *row = rgb + (y - 1) * stride;
        double edge = row_change(row, stride)
            - (row_change(row - 2 * stride, stride)
               + row_change(row + 2 * stride, stride)) * 0.5;
        /* Ignore outer borders for the single strong-edge test. */
        if (y >= 16 && y + 16 <= height && edge > edges[3]) edges[3] = edge;
        if (edge > edges[0]) {
            edges[2] = edges[1];
            edges[1] = edges[0];
            edges[0] = edge;
        } else if (edge > edges[1]) {
            edges[2] = edges[1];
            edges[1] = edge;
        } else if (edge > edges[2]) {
            edges[2] = edge;
        }
    }

}
