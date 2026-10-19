# Design Doc: AI Image Understanding & Content Matching Engine
 
## 1. Problem
 
Given a library of images and a set of blog posts, the system should understand what is in each image, tag it, and suggest the right image for each post based on meaning, not filenames or keywords. A post about red foxes should get the red-fox photo. A similar-looking wolf photo must be rejected, and if nothing is good enough the system must say "no confident match" instead of guessing.
 
The core value is avoiding wrong matches, not finding matches. The mismatch guard is the heart of the project.

### Categories (fixed list)
 
`animal`, `bird`, `plant`, `food`, `vehicle`, `building`, `landscape`, `person`, `technology`, `furniture`, `other`
 
Rule: only ever **add** categories, never rename or split one, because that would force re-tagging every image. `other` is the catch-all so odd images are not forced into the wrong box.

## 4. Image corpus plan
 
Around 41 images from Unsplash / Pexels (license checked), kept small and committed or fetched by a download script.
 
| Category | Planned images | Notes |
|---|---|---|
| animal | 12 | Main test group: fox, wolf, dog, bear, deer. Deliberate near-misses (fox vs wolf vs dog) |
| bird | 5 | |
| plant | 5 | |
| food | 5 | |
| vehicle | 5 | |
| landscape | 5 | |
| building | 4 | |
 
Include at least one deliberately blurry or ambiguous image so a low-confidence flag can be demonstrated.
