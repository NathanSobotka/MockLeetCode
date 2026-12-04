# Classic problems roster (Phase 5)

Classic interview problems, **rewritten from scratch** (description, examples, tests and hints are
original; only the well-known task and name are shared) with a link to the LeetCode page. Files are
`content/problems/NNNN-<slug>.yaml`, numbered from 0031 up.

## Workflow for each problem
1. Write the YAML: description in our own words, hand-worked examples, constraints, signature,
   reference solution, an **independent brute force**, a generator (`small` / `large` / `max`), hints 1–4,
   and test **inputs only** (one line each: `- input: {...}`), at least 8 hidden ones covering the edge cases.
2. `python -m app.content fill --only <slug>`: computes each `expected` by running the brute force,
   and refuses to write anything if the reference disagrees.
3. `python -m app.content validate --only <slug>`: reference vs. all tests, 500 random brute-force
   cross-checks, and a speed check at max size.
4. `python -m app.content sync`: loads it into the app.

## Already covered by an original (not added again as classics)
Valid Palindrome (125) → mirror-phrase · Two Sum II (167) → pair-to-target · Valid Parentheses (20) →
balanced-brackets · Time Needed to Buy Tickets (2073) → ticket-counter-line · Reverse Linked List (206) →
reverse-a-playlist · Search Insert Position (35) → shelf-insert-position · Maximum Depth of Binary Tree (104)
→ deepest-branch · Meeting Rooms (252) → non-clashing-bookings · Group Anagrams (49) → anagram-buckets ·
Longest Substring with At Most K Distinct (340) → longest-stretch-k-colors · Remove Nth Node From End (19) →
drop-kth-car-from-end · Search in Rotated Sorted Array (33) → rotated-shelf-search · Average of Levels (637)
→ level-averages · Number of Islands (200) → count-the-lakes · Course Schedule II (210) → course-unlock-order ·
Combination Sum (39) → target-sum-bundles · Jump Game II (45) → fewest-stone-hops · Merge Intervals (56) →
merge-reservations · Coin Change (322) → fewest-coins-for-change · Minimum Window Substring (76) →
smallest-window-required-letters · Merge k Sorted Lists (23) → merge-k-sorted-feeds · Cheapest Flights Within
K Stops (787) → cheapest-route-k-transfers · N-Queens II (52) → queens-on-the-board · Edit Distance (72) →
edit-steps-between-words · Largest Rectangle in Histogram (84) → largest-skyline-rectangle

## Batches
| # | Concept focus | Files | Status |
|---|---|---|---|
| 1 | Arrays & hashing | 0031–0055 | done: 25/25 valid, synced |
| 2 | Two pointers & sliding window | 0056–0080 | done: 25/25 valid, synced |
| 3 | Stacks & queues | 0081–0105 | done: 25/25 valid, synced |
| 4 | Binary search | 0106–0130 | done: 25/25 valid, synced |
| 5 | Linked lists | 0131–0155 | done: 25/25 valid, synced |
| 6 | Trees | 0156–0180 | done: 25/25 valid, synced |
| 7 | BST, tries & more trees | 0181–0205 | done: 25/25 valid, synced |
| 8 | Heaps | 0206–0230 | done: 25/25 valid, synced |
| 9 | Intervals | 0231–0255 | done: 25/25 valid, synced |
| 10 | Greedy | 0256–0280 | done: 25/25 valid, synced |
| 11 | Graphs 1 (grids, BFS/DFS, union-find) | 0281–0305 | done: 25/25 valid, synced |
| 12 | Graphs 2 (topo sort, Dijkstra, MST, bridges) | 0306–0330 | done: 25/25 valid, synced |
| 13 | Backtracking | 0331–0355 | done: 25/25 valid, synced |
| 14 | Dynamic programming 1 (1D, sequences, knapsack counts) | 0356–0380 | done: 25/25 valid, synced |
| 15 | Dynamic programming 2 (grids, two strings, intervals) | 0381–0405 | done: 25/25 valid, synced |
| 16 | Dynamic programming 3 (stocks, games, knapsack variants, subsequences) | 0406–0430 | done: 25/25 valid, synced |
| 17 | Strings | 0431–0455 | done: 25/25 valid, synced |
| 18 | Top-up: arrays, hash maps, sliding window, two pointers, queues | 0456–0480 | done: 25/25 valid, synced |
| 19 | Queues/deques + easy top-up | 0481–0505 | done: 25/25 valid, synced |

### Batch 1: arrays & hashing
Two Sum (1) · Contains Duplicate (217) · Valid Anagram (242) · Top K Frequent Elements (347) ·
Product of Array Except Self (238) · Valid Sudoku (36) · Longest Consecutive Sequence (128) ·
Majority Element (169) · Best Time to Buy and Sell Stock (121) · Maximum Subarray (53) · Move Zeroes (283) ·
Merge Sorted Array (88) · Rotate Array (189) · Subarray Sum Equals K (560) · Missing Number (268) ·
Single Number (136) · Intersection of Two Arrays II (350) · Isomorphic Strings (205) · Word Pattern (290) ·
Ransom Note (383) · First Missing Positive (41) · Sort Colors (75) · Spiral Matrix (54) · Rotate Image (48) ·
Set Matrix Zeroes (73)

### Batch 2: two pointers & sliding window
3Sum (15) · Container With Most Water (11) · Trapping Rain Water (42) · Remove Duplicates from Sorted Array (26) ·
Squares of a Sorted Array (977) · Is Subsequence (392) · Reverse String (344) · Valid Palindrome II (680) ·
3Sum Closest (16) · 4Sum (18) · Boats to Save People (881) · Remove Duplicates from Sorted Array II (80) ·
Remove Element (27) · Longest Substring Without Repeating Characters (3) · Longest Repeating Character
Replacement (424) · Permutation in String (567) · Sliding Window Maximum (239) · Minimum Size Subarray Sum (209) ·
Find All Anagrams in a String (438) · Max Consecutive Ones III (1004) · Contains Duplicate II (219) ·
Maximum Points You Can Obtain from Cards (1423) · Subarray Product Less Than K (713) · Longest Subarray of 1's
After Deleting One Element (1493) · Grumpy Bookstore Owner (1052)

### Batch 3: stacks & queues
Min Stack (155) · Evaluate Reverse Polish Notation (150) · Car Fleet (853) · Simplify Path (71) · Decode String (394) ·
Asteroid Collision (735) · Remove All Adjacent Duplicates In String (1047) · … II (1209) · Backspace String Compare (844) ·
Basic Calculator II (227) · Basic Calculator (224) · Online Stock Span (901) · Implement Queue using Stacks (232) ·
Baseball Game (682) · Minimum Remove to Make Valid Parentheses (1249) · Longest Valid Parentheses (32) ·
Remove K Digits (402) · Sum of Subarray Minimums (907) · Maximal Rectangle (85) · 132 Pattern (456) ·
Validate Stack Sequences (946) · Number of Recent Calls (933) · Design Circular Queue (622) · Dota2 Senate (649) ·
Shortest Subarray with Sum at Least K (862)
Skipped as duplicates of originals: Daily Temperatures / Next Greater Element (→ next-taller-building).

### Batch 4: binary search
Binary Search (704) · Find Minimum in Rotated Sorted Array (153) · Search a 2D Matrix (74) · Koko Eating Bananas (875) ·
Time Based Key-Value Store (981) · Median of Two Sorted Arrays (4) · Find First and Last Position (34) · Sqrt(x) (69) ·
Valid Perfect Square (367) · Search in Rotated Sorted Array II (81) · Find Minimum in Rotated Sorted Array II (154) ·
Find Peak Element (162) · Capacity To Ship Packages (1011) · Split Array Largest Sum (410) ·
Single Element in a Sorted Array (540) · Search a 2D Matrix II (240) · Kth Smallest Element in a Sorted Matrix (378) ·
Find K Closest Elements (658) · Minimum Speed to Arrive on Time (1870) · Magnetic Force Between Two Balls (1552) ·
Successful Pairs of Spells and Potions (2300) · Arranging Coins (441) · H-Index II (275) ·
Minimum Number of Days to Make m Bouquets (1482) · Kth Missing Positive Number (1539)
Skipped as duplicates of originals: Search Insert Position (→ shelf-insert-position), Search in Rotated Sorted Array (→ rotated-shelf-search).
Skipped as interactive: First Bad Version, Guess Number Higher or Lower.

### Batch 5: linked lists
Merge Two Sorted Lists (21) · Reorder List (143) · Add Two Numbers (2) · Remove Duplicates from Sorted List (83) ·
… II (82) · Middle of the Linked List (876) · Palindrome Linked List (234) · Remove Linked List Elements (203) ·
Reverse Linked List II (92) · Rotate List (61) · Swap Nodes in Pairs (24) · Reverse Nodes in k-Group (25) ·
Odd Even Linked List (328) · Partition List (86) · Sort List (148) · Insertion Sort List (147) · Add Two Numbers II (445) ·
LRU Cache (146) · Design Linked List (707) · Maximum Twin Sum (2130) · Delete the Middle Node (2095) ·
Merge In Between Linked Lists (1669) · Convert Binary Number in a Linked List (1290) · Split Linked List in Parts (725) ·
Find the Duplicate Number (287)
Skipped as duplicates of originals: Reverse Linked List (206), Remove Nth Node From End (19), Merge k Sorted Lists (23).
**Deferred (needs harness support, an Opus/sandbox task):** Linked List Cycle (141), Linked List Cycle II (142),
Intersection of Two Linked Lists (160), Copy List with Random Pointer (138), Delete Node in a Linked List (237). The
harness only builds plain lists from arrays; these need cycle/shared-tail/random-pointer input construction.

### Batch 6: trees
Invert Binary Tree (226) · Same Tree (100) · Subtree of Another Tree (572) · Diameter of Binary Tree (543) ·
Balanced Binary Tree (110) · Level Order Traversal (102) · Right Side View (199) · Count Good Nodes (1448) ·
Validate BST (98) · Kth Smallest in a BST (230) · LCA of a BST (235) · Construct from Preorder+Inorder (105) ·
Binary Tree Maximum Path Sum (124) · Symmetric Tree (101) · Path Sum (112) · Path Sum II (113) ·
Inorder Traversal (94) · Zigzag Level Order (103) · LCA of a Binary Tree (236, values instead of node refs) ·
Flatten Binary Tree to Linked List (114) · Sum Root to Leaf Numbers (129) · Merge Two Binary Trees (617) ·
House Robber III (337) · Path Sum III (437) · Construct from Inorder+Postorder (106)
Skipped as duplicates of originals: Maximum Depth (104 → deepest-branch), Average of Levels (637 → level-averages).
Tree generators share helpers (level_order / random_shape / random_tree / random_bst) pasted into each file's
`generator:` block (they're exec'd in one namespace, so helper functions work).

### Batch 7: BST, tries & more trees
Implement Trie (208) · Add and Search Words (211) · Word Search II (212) · Insert into a BST (701, checker) ·
Delete Node in a BST (450, checker) · Search in a BST (700) · Sorted Array to BST (108, checker) · Two Sum IV (653) ·
Range Sum of BST (938) · Minimum Absolute Difference in BST (530) · Trim a BST (669) · Replace Words (648) ·
Maximum Width of Binary Tree (662) · Binary Tree Paths (257) · Sum of Left Leaves (404) · Minimum Depth (111) ·
Cousins in Binary Tree (993) · All Nodes Distance K (863, target by value) · Count Complete Tree Nodes (222) ·
Leaf-Similar Trees (872) · Find Mode in BST (501) · Map Sum Pairs (677) · Recover BST (99) ·
Vertical Order Traversal (987) · Binary Tree Cameras (968)
Not authored: BST Iterator (173) and Serialize/Deserialize (297): class problems whose constructor takes a tree;
the class-kind harness doesn't convert constructor args by type (would need a harness change).
BST checkers rebuild the returned level-order array on the host and check BST order + the exact value multiset
(+ balance for 108); verified they reject wrong trees.

### Batch 8: heaps
Last Stone Weight (1046) · K Closest Points to Origin (973) · Task Scheduler (621) · Design Twitter (355) ·
Find Median from Data Stream (295) · Top K Frequent Words (692) · Reorganize String (767, checker) ·
Sort Characters By Frequency (451, checker) · Ugly Number II (264) · Find K Pairs with Smallest Sums (373, checker) ·
IPO (502) · Single-Threaded CPU (1834) · Seat Reservation Manager (1845) ·
Smallest Range Covering Elements from K Lists (632) · Furthest Building You Can Reach (1642) ·
Maximum Performance of a Team (1383) · Process Tasks Using Servers (1882) · Longest Happy String (1405, checker) ·
Minimum Number of Refueling Stops (871) · Car Pooling (1094) · Maximum Subsequence Score (2542) ·
Total Cost to Hire K Workers (2462) · Minimum Cost to Connect Sticks (1167) · Sliding Window Median (480) ·
K-th Smallest Prime Fraction (786)
Skipped as duplicates of originals: Kth Largest in a Stream (703), Kth Largest Element (215). Kth Smallest in a
Sorted Matrix (378) was already 0122.

### Batch 9: intervals
Insert Interval (57) · Non-overlapping Intervals (435) · Meeting Rooms II (253) · Interval List Intersections (986) ·
Minimum Number of Arrows to Burst Balloons (452) · Remove Covered Intervals (1288) · Summary Ranges (228) ·
Partition Labels (763) · Minimum Interval to Include Each Query (1851) · My Calendar I (729) · My Calendar II (731) ·
Data Stream as Disjoint Intervals (352) · Divide Intervals Into Minimum Number of Groups (2406) ·
Remove Interval (1272) · Total Poisoned Duration (495) · Maximum Length of Pair Chain (646) · Video Stitching (1024) ·
Minimum Number of Taps to Open to Water a Garden (1326) · Meeting Rooms III (2402) · Find Right Interval (436) ·
Maximum Profit in Job Scheduling (1235) · Range Module (715) · Employee Free Time (759) · Meeting Scheduler (1229) ·
Missing Ranges (163)
Skipped as duplicates of originals: Meeting Rooms (252), Merge Intervals (56).

### Batch 10: greedy
Jump Game (55) · Gas Station (134) · Hand of Straights (846) · Merge Triplets to Form Target Triplet (1899) ·
Valid Parenthesis String (678) · Assign Cookies (455) · Lemonade Change (860) · Candy (135) ·
Best Time to Buy and Sell Stock II (122) · Maximum Units on a Truck (1710) · Optimal Partition of String (2405) ·
Two City Scheduling (1029) · Queue Reconstruction by Height (406) · String Without AAA or BBB (984, checker) ·
Can Place Flowers (605) · Maximize Sum After K Negations (1005) · Minimum Cost to Move Chips (1217) ·
Minimum Rounds to Complete All Tasks (2244) · Bag of Tokens (948) · Advantage Shuffle (870, checker) ·
Largest Number (179) · Reduce Array Size to The Half (1338) · Maximum Number of Coins You Can Get (1561) ·
Broken Calculator (991) · Minimum Deletions to Make Character Frequencies Unique (1647)
Skipped as a duplicate of an original: Jump Game II (45). Remove K Digits (402) and Partition Labels (763) were
already in earlier batches.

### Batch 11: graphs 1
Max Area of Island (695) · Island Perimeter (463) · Flood Fill (733) · Rotting Oranges (994) ·
Walls and Gates (286) · Surrounded Regions (130) · Pacific Atlantic Water Flow (417) ·
Find if Path Exists in Graph (1971) · Number of Provinces (547) ·
Number of Connected Components in an Undirected Graph (323) · Graph Valid Tree (261) ·
Redundant Connection (684) · Word Ladder (127) · Open the Lock (752) · Shortest Path in Binary Matrix (1091) ·
01 Matrix (542) · Keys and Rooms (841) · Is Graph Bipartite? (785) · Number of Enclaves (1020) ·
Number of Closed Islands (1254) · Shortest Bridge (934) · As Far from Land as Possible (1162) ·
Count Sub Islands (1905) · All Paths From Source to Target (797) · Reorder Routes to Make All Paths Lead to the City Zero (1466)
Skipped as duplicates of originals: Number of Islands (200, "Count the Lakes"), Course Schedule II (210, "Course
Unlock Order"). Clone Graph (133) deferred: needs a graph-node type in the harness (Opus task).

### Batch 12: graphs 2
Course Schedule (207) · Network Delay Time (743) · Min Cost to Connect All Points (1584) · Swim in Rising Water (778) ·
Path With Minimum Effort (1631) · Path with Maximum Probability (1514, float) · Alien Dictionary (269, checker) ·
Reconstruct Itinerary (332, start airport "HUB") · Evaluate Division (399, float) · Accounts Merge (721) ·
Critical Connections in a Network (1192) · Minimum Height Trees (310) · Find Eventual Safe States (802) ·
Minimum Number of Vertices to Reach All Nodes (1557) · Find the Town Judge (997) · Maximal Network Rank (1615) ·
Number of Operations to Make Network Connected (1319) · Satisfiability of Equality Equations (990) ·
Smallest String With Swaps (1202) · Shortest Path with Alternating Colors (1129) · Bus Routes (815) ·
Shortest Path in a Grid with Obstacles Elimination (1293) · Reachable Nodes With Restrictions (2368) ·
Minimum Score of a Path Between Two Cities (2492) · Lexicographically Smallest Equivalent String (1061)
Skipped as a duplicate of an original: Cheapest Flights Within K Stops (787, "Cheapest Route with ≤k Transfers").

### Batch 13: backtracking
Subsets (78) · Subsets II (90) · Permutations (46) · Permutations II (47) · Combinations (77) ·
Combination Sum II (40) · Combination Sum III (216) · Letter Combinations of a Phone Number (17) ·
Generate Parentheses (22) · Word Search (79) · Palindrome Partitioning (131) · Restore IP Addresses (93) ·
Sudoku Solver (37, in place, checker) · Partition to K Equal Sum Subsets (698) · Matchsticks to Square (473) ·
Letter Case Permutation (784) · Binary Watch (401) · Gray Code (89, checker) · Letter Tile Possibilities (1079) ·
Beautiful Arrangement (526) · The k-th Happy String (1415) · Unique Paths III (980) · Path with Maximum Gold (1219) ·
Fair Distribution of Cookies (2305) · Non-decreasing Subsequences (491)
Skipped as duplicates of originals: Combination Sum (39, "Target Sum Bundles"), N-Queens / N-Queens II (51/52,
"Queens on the Board"). Word Search II (212) was already in Batch 7.

### Batch 14: dynamic programming 1
Climbing Stairs (70) · Min Cost Climbing Stairs (746) · House Robber (198) · House Robber II (213) ·
Longest Palindromic Substring (5) · Palindromic Substrings (647) · Decode Ways (91) · Maximum Product Subarray (152) ·
Word Break (139) · Longest Increasing Subsequence (300) · Partition Equal Subset Sum (416) · Coin Change II (518) ·
Combination Sum IV (377) · Target Sum (494) · Perfect Squares (279) · Delete and Earn (740) ·
Minimum Cost For Tickets (983) · N-th Tribonacci Number (1137) · Solving Questions With Brainpower (2140) ·
Arithmetic Slices (413) · Integer Break (343) · Unique Binary Search Trees (96) · 2 Keys Keyboard (650) ·
Count Vowels Permutation (1220) · Domino and Tromino Tiling (790)
Skipped as a duplicate of an original: Coin Change (322, "Fewest Coins for Change").

### Batch 15: dynamic programming 2
Unique Paths (62) · Unique Paths II (63) · Minimum Path Sum (64) · Triangle (120) ·
Minimum Falling Path Sum (931) · Maximal Square (221) · Count Square Submatrices (1277) ·
Longest Common Subsequence (1143) · Delete Operation for Two Strings (583) · Minimum ASCII Delete Sum (712) ·
Uncrossed Lines (1035) · Maximum Length of Repeated Subarray (718) · Distinct Subsequences (115) ·
Interleaving String (97) · Regular Expression Matching (10) · Wildcard Matching (44) ·
Longest Palindromic Subsequence (516) · Minimum Insertion Steps to Make a String Palindrome (1312) ·
Dungeon Game (174) · Longest Increasing Path in a Matrix (329) · Max Dot Product of Two Subsequences (1458) ·
Scramble String (87) · Palindrome Partitioning II (132) · Out of Boundary Paths (576) · Knight Probability in Chessboard (688)
Skipped as a duplicate of an original: Edit Distance (72, "Edit Steps Between Words").

### Batch 16: dynamic programming 3
Best Time to Buy and Sell Stock III (123) · IV (188) · with Cooldown (309) · with Transaction Fee (714) ·
Burst Balloons (312) · Minimum Cost to Cut a Stick (1547) · Predict the Winner (486) · Stone Game II (1140) ·
Stone Game III (1406) · Ones and Zeroes (474) · Last Stone Weight II (1049) · Profitable Schemes (879) ·
Tallest Billboard (956) · Russian Doll Envelopes (354) · Number of Longest Increasing Subsequence (673) ·
Largest Divisible Subset (368, checker) · Longest String Chain (1048) · Wiggle Subsequence (376) ·
Longest Arithmetic Subsequence of Given Difference (1218) · Longest Arithmetic Subsequence (1027) ·
Frog Jump (403) · Best Team With No Conflicts (1626) · Knight Dialer (935) ·
Number of Dice Rolls With Target Sum (1155) · Minimum Difficulty of a Job Schedule (1335)
Not used: Stone Game (877, the answer is always true), Super Egg Drop (887, left for a later batch).

### Batch 17: strings
Longest Common Prefix (14) · Roman to Integer (13) · Integer to Roman (12) · Zigzag Conversion (6) ·
String to Integer (atoi) (8) · Find the Index of the First Occurrence in a String (28) · Count and Say (38) ·
Multiply Strings (43) · Add Binary (67) · Add Strings (415) · Reverse Words in a String (151) ·
Compare Version Numbers (165) · Excel Sheet Column Title (168) · Excel Sheet Column Number (171) ·
Shortest Palindrome (214) · Integer to English Words (273) · Text Justification (68) ·
Repeated Substring Pattern (459) · Longest Palindrome (409) · First Unique Character in a String (387) ·
Count Binary Substrings (696) · Greatest Common Divisor of Strings (1071) ·
Determine if Two Strings Are Close (1657) · Repeated String Match (686) · Substring with Concatenation of All Words (30)
Skipped as a duplicate of an original: Group Anagrams (49, "Anagram Buckets").

### Batch 18: top-up for thin concepts
Arrays: Next Permutation (31) · Pascal's Triangle (118) · Plus One (66) · Max Consecutive Ones (485) ·
Find All Numbers Disappeared in an Array (448) · Spiral Matrix II (59) · Game of Life (289) · Find Pivot Index (724)
Hash maps: Intersection of Two Arrays (349) · Happy Number (202) · 4Sum II (454) · Continuous Subarray Sum (523) ·
Contiguous Array (525) · Subarray Sums Divisible by K (974) · Equal Row and Column Pairs (2352)
Sliding window: Maximum Number of Vowels in a Substring of Given Length (1456) ·
Maximum Sum of Distinct Subarrays With Length K (2461) · Minimum Operations to Reduce X to Zero (1658) ·
Frequency of the Most Frequent Element (1838) · Maximum Erasure Value (1695)
Two pointers: Reverse Vowels of a String (345) · Max Number of K-Sum Pairs (1679) · Long Pressed Name (925)
Queues: Number of Students Unable to Eat Lunch (1700) · Reveal Cards In Increasing Order (950)
Skipped as duplicates of originals: Two Sum II (167), Valid Palindrome (125), Maximum Average Subarray I (643),
Fruit Into Baskets (904), Time Needed to Buy Tickets (2073).

### Batch 19: queues/deques and easy top-up
Queues (design): Implement Stack using Queues (225) · Design Circular Deque (641) · Design Front Middle Back Queue (1670)
Queues (monotonic deque / simulation): Find the Winner of the Circular Game (1823) · Jump Game VI (1696) ·
Longest Continuous Subarray With Absolute Diff ≤ Limit (1438) · Constrained Subsequence Sum (1425) · Max Value of Equation (1499)
Arrays: Monotonic Array (896) · Valid Mountain Array (941) · Replace Elements with Greatest Element on Right Side (1299) ·
Kids With the Greatest Number of Candies (1431) · Find the Highest Altitude (1732) ·
How Many Numbers Are Smaller Than the Current Number (1365) · Matrix Diagonal Sum (1572)
Hash maps: Find the Difference of Two Arrays (2215) · Unique Number of Occurrences (1207) · Number of Good Pairs (1512)
Two pointers: Merge Strings Alternately (1768) · Append Characters to String to Make Subsequence (2486)
Sliding window: K Radius Subarray Averages (2090) · Sub-arrays of Size K with Average ≥ Threshold (1343)
Stacks: Removing Stars From a String (2390) · Make The String Great (1544)
DP: Maximum Sum Circular Subarray (918)
