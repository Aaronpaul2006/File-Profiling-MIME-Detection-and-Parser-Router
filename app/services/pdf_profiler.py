import logging
from typing import List, Optional, Tuple
import pypdf
from pydantic import BaseModel

logger = logging.getLogger(__name__)


class PdfAnalysisResult(BaseModel):
    page_count: Optional[int] = None
    encrypted: bool = False
    corrupt: bool = False
    native_text_ratio: Optional[float] = None
    image_only_page_ratio: Optional[float] = None
    extracted_text: str = ""


def get_sample_page_indices(total_pages: int, max_samples: int = 10) -> List[int]:
    """
    Sampling Strategy:
    - If total_pages <= max_samples, sample all pages.
    - Otherwise, sample the first 3 pages, last 2 pages, and pick evenly spaced
      intermediate pages to reach max_samples.
    """
    if total_pages <= max_samples:
        return list(range(total_pages))

    indices = {0, 1, 2, total_pages - 2, total_pages - 1}
    step = (total_pages - 1) / (max_samples - 1) if max_samples > 1 else 1
    for i in range(max_samples):
        idx = int(round(i * step))
        if 0 <= idx < total_pages:
            indices.add(idx)

    sorted_indices = sorted(list(indices))
    return sorted_indices[:max_samples]


def analyze_pdf(storage_path: str) -> PdfAnalysisResult:
    """
    Analyzes a PDF file for page count, encryption, corruption, and page sampling ratios.
    Catches all pypdf parsing errors gracefully to prevent 500 crashes on corrupt or encrypted files.
    """
    result = PdfAnalysisResult()

    try:
        reader = pypdf.PdfReader(storage_path)
    except Exception as e:
        logger.warning(f"Failed to open/parse PDF at {storage_path}: {e}")
        result.corrupt = True
        return result

    # Check encryption status
    try:
        if reader.is_encrypted:
            result.encrypted = True
            # Attempt decryption with empty password just in case it's unencrypted-user
            try:
                decrypted = reader.decrypt("")
                if decrypted == pypdf.PasswordResult.NOT_DECRYPTED:
                    return result
            except Exception:
                return result
    except Exception as e:
        logger.warning(f"Error checking encryption for PDF at {storage_path}: {e}")
        result.encrypted = True
        return result

    # Extract page count
    try:
        num_pages = len(reader.pages)
        result.page_count = num_pages
    except Exception as e:
        logger.warning(f"Error getting page count for PDF at {storage_path}: {e}")
        result.corrupt = True
        return result

    if num_pages == 0:
        result.native_text_ratio = 0.0
        result.image_only_page_ratio = 0.0
        return result

    # Sample pages
    sampled_indices = get_sample_page_indices(num_pages, max_samples=10)

    native_text_count = 0
    image_only_count = 0
    extracted_text_chunks: List[str] = []

    for idx in sampled_indices:
        try:
            page = reader.pages[idx]
            text = page.extract_text() or ""
            clean_text = text.strip()

            # Threshold for considering page to have extractable native text vs image-only
            if len(clean_text) > 20:
                native_text_count += 1
                if len(extracted_text_chunks) < 5:
                    extracted_text_chunks.append(clean_text)
            else:
                image_only_count += 1
        except Exception as e:
            logger.warning(f"Error extracting text from PDF page {idx} at {storage_path}: {e}")
            image_only_count += 1

    total_sampled = len(sampled_indices)
    if total_sampled > 0:
        result.native_text_ratio = round(native_text_count / total_sampled, 4)
        result.image_only_page_ratio = round(image_only_count / total_sampled, 4)
    else:
        result.native_text_ratio = 0.0
        result.image_only_page_ratio = 0.0

    result.extracted_text = " ".join(extracted_text_chunks)
    return result
