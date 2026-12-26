# System audit after Phase 7

## New camera-tag check

This is a development follow-up. Preserve the [original locked evaluation](results/phase7/README.md) at commit 691883f. No evaluation photos are training inputs. Keep the released prefix checkpoints, 512-call beam and disabled automatic approval policy. The six deduplicated training runs are experiments only.

Check the 3,000 previous original digests against the historical photos and pinned archives. Select at most 40 new eligible native baseline JPEGs with one distinct normalized EXIF model tag per photo, excluding all observed previous tags and exact, pixel and near-duplicate matches. Use seed 71073 and files of 16,384 to 512,000 bytes from the pinned Pets and Imagenette collections. The selection produced 32 photos in four groups. Only 34 historical photos carried readable model tags. This checks novelty among observed labels. It cannot establish camera independence where metadata is missing.

For every group, create a new shuffled variable layout and a matching image with one random scan bit changed after the first cluster in every photo. Record the private manifest before recovery. Count all intact and damaged targets, review candidates, incorrect candidates, warnings, saved ranges and withheld files. Run the ordinary blind reader first. In a separate process, test recovery using the trusted pre-loss digest catalog. Check exact content, saved offsets, allocation, overlap and coverage independently. Never use the catalog in the blind run or combine its results with blind recall. Do not revise either algorithm in response to the new evaluation scores.
