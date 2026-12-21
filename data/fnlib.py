"""알고리즘·자료구조·유틸리티 함수 과제 모음 (직접 작성, 모든 구현은 preprocess 단계에서 테스트로 검증).

hold=True 인 과제는 학습 데이터에 어떤 형태로도 넣지 않고 '처음 보는 알고리즘' 평가에만 쓴다.
구현 본문에서 P1, P2, P3 는 매개변수 자리, NAME 은 함수 이름 자리.
"""
FNS = []
POOLS = {
    "a": ["arr", "nums", "list", "values", "items", "data"], "a2": ["other", "arr2", "second", "rest"],
    "s": ["str", "text", "input", "word"], "s2": ["sub", "pattern", "target", "other"],
    "n": ["n", "num", "value", "count"], "n2": ["m", "limit", "size", "step"], "n3": ["end", "upper", "top", "hiVal"],
    "o": ["obj", "source", "record", "entry"], "f": ["fn", "func", "callback", "handler"],
    "m": ["matrix", "grid", "table", "mat"], "k": ["key", "prop", "field", "name"], "x": ["target", "item", "needle", "wanted"],
}


def F(key, names, ptypes, ko, en, impls, tests, hold=False, raw=False):
    FNS.append(dict(key=key, names=names, ptypes=ptypes.split() if ptypes else [], ko=ko, en=en,
                    impls=impls if isinstance(impls, list) else [impls], tests=tests, hold=hold, raw=raw))


# ---------------------------------------------------------------- 배열
F("sum", ["sumArray", "arraySum", "addAll"], "a", ["배열의 모든 숫자를 더한 합을 반환하는", "숫자 배열의 합계를 구하는"], ["returns the sum of all numbers in an array"],
  ["let res = 0;\nfor (const x of P1) {\n  res += x;\n}\nreturn res;", "return P1.reduce((acc, x) => acc + x, 0);"],
  [("[1, 2, 3]", 6), ("[]", 0), ("[-5, 5, 10]", 10)])
F("product", ["productOf", "multiplyAll", "arrayProduct"], "a", ["배열의 모든 숫자를 곱한 값을 반환하는"], ["returns the product of all numbers in an array"],
  ["let res = 1;\nfor (const x of P1) {\n  res *= x;\n}\nreturn res;", "return P1.reduce((acc, x) => acc * x, 1);"],
  [("[1, 2, 3, 4]", 24), ("[]", 1), ("[5, -2]", -10)])
F("max", ["maxOf", "findMax", "largest"], "a", ["배열에서 가장 큰 수를 반환하는", "숫자 배열의 최댓값을 찾는"], ["returns the largest number in an array"],
  ["let res = P1[0];\nfor (let i = 1; i < P1.length; i++) {\n  if (P1[i] > res) res = P1[i];\n}\nreturn res;", "return Math.max(...P1);"],
  [("[1, 9, 3]", 9), ("[-4, -2, -8]", -2), ("[7]", 7)])
F("min", ["minOf", "findMin", "smallest"], "a", ["배열에서 가장 작은 수를 반환하는", "숫자 배열의 최솟값을 찾는"], ["returns the smallest number in an array"],
  ["let res = P1[0];\nfor (let i = 1; i < P1.length; i++) {\n  if (P1[i] < res) res = P1[i];\n}\nreturn res;", "return Math.min(...P1);"],
  [("[4, 9, 3]", 3), ("[-4, -2, -8]", -8), ("[7]", 7)])
F("average", ["average", "mean", "avgOf"], "a", ["배열의 평균을 반환하는(빈 배열이면 0)"], ["returns the average of an array, or 0 if it is empty"],
  ["if (P1.length === 0) return 0;\nlet acc = 0;\nfor (const x of P1) {\n  acc += x;\n}\nreturn acc / P1.length;"],
  [("[2, 4, 6]", 4), ("[]", 0), ("[1, 2]", 1.5)])
F("reverseArray", ["reverseArray", "reversed", "flipArray"], "a", ["배열을 뒤집은 새 배열을 반환하는(원본은 그대로)"], ["returns a new array with the elements in reverse order"],
  ["const res = [];\nfor (let i = P1.length - 1; i >= 0; i--) {\n  res.push(P1[i]);\n}\nreturn res;", "return [...P1].reverse();"],
  [("[1, 2, 3]", [3, 2, 1]), ("[]", []), ("['a', 'b']", ["b", "a"])])
F("unique", ["unique", "removeDuplicates", "dedupe"], "a", ["배열에서 중복을 제거한 새 배열을 반환하는"], ["removes duplicate values from an array"],
  ["return [...new Set(P1)];", "const res = [];\nfor (const x of P1) {\n  if (!res.includes(x)) res.push(x);\n}\nreturn res;"],
  [("[1, 2, 2, 3, 1]", [1, 2, 3]), ("[]", []), ("['a', 'a']", ["a"])])
F("flatten", ["flatten", "flattenDeep", "flat"], "a", ["중첩된 배열을 1차원 배열로 펼치는"], ["flattens a nested array into a single-level array"],
  ["const res = [];\nfor (const x of P1) {\n  if (Array.isArray(x)) {\n    res.push(...NAME(x));\n  } else {\n    res.push(x);\n  }\n}\nreturn res;"],
  [("[1, [2, [3, 4]], 5]", [1, 2, 3, 4, 5]), ("[]", []), ("[[1], [2]]", [1, 2])])
F("chunk", ["chunk", "splitIntoChunks", "chunkArray"], "a n2", ["배열을 주어진 크기만큼씩 잘라 2차원 배열로 반환하는"], ["splits an array into chunks of a given size"],
  ["const res = [];\nfor (let i = 0; i < P1.length; i += P2) {\n  res.push(P1.slice(i, i + P2));\n}\nreturn res;"],
  [("[1, 2, 3, 4, 5], 2", [[1, 2], [3, 4], [5]]), ("[], 3", []), ("[1, 2, 3], 3", [[1, 2, 3]])])
F("range", ["range", "makeRange", "numberRange"], "n n3", ["시작 값부터 끝 값까지(끝 포함) 정수 배열을 만드는"], ["returns an array of integers from start to end inclusive"],
  ["const res = [];\nfor (let i = P1; i <= P2; i++) {\n  res.push(i);\n}\nreturn res;"],
  [("1, 5", [1, 2, 3, 4, 5]), ("3, 3", [3]), ("5, 1", [])])
F("secondLargest", ["secondLargest", "secondMax"], "a", ["배열에서 두 번째로 큰 서로 다른 수를 반환하는"], ["returns the second largest distinct number in an array"],
  ["const s = [...new Set(P1)].sort((a, b) => b - a);\nreturn s[1];"],
  [("[1, 5, 3]", 3), ("[9, 9, 4, 7]", 7), ("[-1, -2]", -2)], hold=True)
F("rotateLeft", ["rotateLeft", "rotateArray", "shiftLeft"], "a n2", ["배열을 왼쪽으로 k칸 회전시킨 새 배열을 반환하는"], ["rotates an array to the left by k positions"],
  ["if (P1.length === 0) return [];\nconst k = P2 % P1.length;\nreturn P1.slice(k).concat(P1.slice(0, k));"],
  [("[1, 2, 3, 4], 1", [2, 3, 4, 1]), ("[1, 2, 3], 5", [3, 1, 2]), ("[], 2", [])])
F("zip", ["zip", "zipArrays", "pairUp"], "a a2", ["두 배열의 같은 위치 원소를 짝지어 [a, b] 쌍의 배열로 반환하는"], ["pairs up elements of two arrays by index"],
  ["const res = [];\nconst len = Math.min(P1.length, P2.length);\nfor (let i = 0; i < len; i++) {\n  res.push([P1[i], P2[i]]);\n}\nreturn res;"],
  [("[1, 2], ['a', 'b']", [[1, "a"], [2, "b"]]), ("[1, 2, 3], [4]", [[1, 4]]), ("[], []", [])])
F("intersection", ["intersection", "commonItems", "intersect"], "a a2", ["두 배열에 공통으로 들어 있는 값만 모은 배열을 반환하는"], ["returns the values present in both arrays"],
  ["return P1.filter((x) => P2.includes(x));"],
  [("[1, 2, 3], [2, 3, 4]", [2, 3]), ("[1], [2]", []), ("[], [1]", [])])
F("difference", ["difference", "without"], "a a2", ["첫 번째 배열에서 두 번째 배열에 있는 값을 뺀 배열을 반환하는"], ["returns the values of the first array that are not in the second"],
  ["return P1.filter((x) => !P2.includes(x));"],
  [("[1, 2, 3], [2]", [1, 3]), ("[1], [1]", []), ("[4, 5], []", [4, 5])], hold=True)
F("isSorted", ["isSorted", "isAscending", "checkSorted"], "a", ["배열이 오름차순으로 정렬되어 있는지 확인하는"], ["checks whether an array is sorted in ascending order"],
  ["for (let i = 1; i < P1.length; i++) {\n  if (P1[i] < P1[i - 1]) return false;\n}\nreturn true;"],
  [("[1, 2, 2, 5]", True), ("[3, 1]", False), ("[]", True)])
F("indexOfMax", ["indexOfMax", "argMax", "maxIndex"], "a", ["가장 큰 값이 있는 위치(인덱스)를 반환하는"], ["returns the index of the largest value"],
  ["let best = 0;\nfor (let i = 1; i < P1.length; i++) {\n  if (P1[i] > P1[best]) best = i;\n}\nreturn best;"],
  [("[1, 9, 3]", 1), ("[5]", 0), ("[2, 2, 7, 7]", 2)])
F("compact", ["compact", "removeFalsy", "cleanArray"], "a", ["배열에서 false, 0, 빈 문자열, null 같은 거짓 값을 제거하는"], ["removes falsy values from an array"],
  ["return P1.filter(Boolean);", "const res = [];\nfor (const x of P1) {\n  if (x) res.push(x);\n}\nreturn res;"],
  [("[0, 1, false, 2, '', 3, null]", [1, 2, 3]), ("[]", []), ("['a', 0]", ["a"])])
F("countOccurrences", ["countOccurrences", "countOf", "howMany"], "a x", ["배열 안에 특정 값이 몇 번 나오는지 세는"], ["counts how many times a value appears in an array"],
  ["let cnt = 0;\nfor (const x of P1) {\n  if (x === P2) cnt++;\n}\nreturn cnt;", "return P1.filter((x) => x === P2).length;"],
  [("[1, 2, 1, 1], 1", 3), ("[], 5", 0), ("['a', 'b'], 'b'", 1)])
F("mostFrequent", ["mostFrequent", "mode", "mostCommon"], "a", ["배열에서 가장 자주 나오는 값을 반환하는"], ["returns the most frequent value in an array"],
  ["const freq = {};\nlet best = P1[0];\nfor (const x of P1) {\n  freq[x] = (freq[x] || 0) + 1;\n  if (freq[x] > freq[best]) best = x;\n}\nreturn best;"],
  [("[1, 2, 2, 3]", 2), ("['a', 'b', 'a']", "a"), ("[7]", 7)])
F("cumulativeSum", ["cumulativeSum", "runningTotal", "prefixSums"], "a", ["누적 합 배열을 반환하는"], ["returns the running totals of an array"],
  ["const res = [];\nlet acc = 0;\nfor (const x of P1) {\n  acc += x;\n  res.push(acc);\n}\nreturn res;"],
  [("[1, 2, 3]", [1, 3, 6]), ("[]", []), ("[5, -5, 2]", [5, 0, 2])])
F("twoSum", ["twoSum", "findPair", "pairWithSum"], "a x", ["더해서 목표 값이 되는 두 원소의 인덱스 쌍을 반환하는(없으면 null)"], ["returns the indices of two numbers that add up to a target, or null"],
  ["const seen = {};\nfor (let i = 0; i < P1.length; i++) {\n  const need = P2 - P1[i];\n  if (seen[need] !== undefined) return [seen[need], i];\n  seen[P1[i]] = i;\n}\nreturn null;"],
  [("[2, 7, 11, 15], 9", [0, 1]), ("[1, 2, 3], 7", None), ("[3, 3], 6", [0, 1])])
F("mergeSorted", ["mergeSorted", "mergeArrays", "mergeTwoSorted"], "a a2", ["정렬된 두 배열을 하나의 정렬된 배열로 합치는"], ["merges two sorted arrays into one sorted array"],
  ["const res = [];\nlet i = 0;\nlet j = 0;\nwhile (i < P1.length && j < P2.length) {\n  if (P1[i] <= P2[j]) {\n    res.push(P1[i++]);\n  } else {\n    res.push(P2[j++]);\n  }\n}\nreturn res.concat(P1.slice(i)).concat(P2.slice(j));"],
  [("[1, 3, 5], [2, 4]", [1, 2, 3, 4, 5]), ("[], [1]", [1]), ("[1, 1], [1]", [1, 1, 1])])
F("median", ["median", "middleValue"], "a", ["배열의 중앙값을 반환하는"], ["returns the median of an array of numbers"],
  ["const s = [...P1].sort((a, b) => a - b);\nconst mid = Math.floor(s.length / 2);\nreturn s.length % 2 === 0 ? (s[mid - 1] + s[mid]) / 2 : s[mid];"],
  [("[3, 1, 2]", 2), ("[4, 1, 3, 2]", 2.5), ("[5]", 5)], hold=True)
F("last", ["lastElement", "lastOf", "tail"], "a", ["배열의 마지막 원소를 반환하는"], ["returns the last element of an array"],
  ["return P1[P1.length - 1];"], [("[1, 2, 3]", 3), ("['x']", "x"), ("[4, 5]", 5)])
F("take", ["take", "firstN", "takeFirst"], "a n2", ["배열의 앞에서 n개만 잘라 반환하는"], ["returns the first n elements of an array"],
  ["return P1.slice(0, P2);"], [("[1, 2, 3], 2", [1, 2]), ("[1], 5", [1]), ("[], 1", [])])
F("spread", ["spread", "valueRange"], "a", ["배열의 최댓값과 최솟값의 차이를 반환하는"], ["returns the difference between the largest and smallest values"],
  ["return Math.max(...P1) - Math.min(...P1);"], [("[1, 9, 3]", 8), ("[5]", 0), ("[-2, 2]", 4)], hold=True)

# ---------------------------------------------------------------- 정렬·탐색
F("bubbleSort", ["bubbleSort", "bubble", "sortBubble"], "a", ["버블 정렬로 배열을 오름차순 정렬한 새 배열을 반환하는"], ["sorts an array in ascending order using bubble sort"],
  ["const res = [...P1];\nfor (let i = 0; i < res.length; i++) {\n  for (let j = 0; j < res.length - 1 - i; j++) {\n    if (res[j] > res[j + 1]) {\n      const tmp = res[j];\n      res[j] = res[j + 1];\n      res[j + 1] = tmp;\n    }\n  }\n}\nreturn res;"],
  [("[3, 1, 2]", [1, 2, 3]), ("[]", []), ("[5, -1, 5, 0]", [-1, 0, 5, 5])])
F("selectionSort", ["selectionSort", "sortSelection", "selectSort"], "a", ["선택 정렬로 배열을 오름차순 정렬한 새 배열을 반환하는"], ["sorts an array in ascending order using selection sort"],
  ["const res = [...P1];\nfor (let i = 0; i < res.length; i++) {\n  let best = i;\n  for (let j = i + 1; j < res.length; j++) {\n    if (res[j] < res[best]) best = j;\n  }\n  const tmp = res[i];\n  res[i] = res[best];\n  res[best] = tmp;\n}\nreturn res;"],
  [("[3, 1, 2]", [1, 2, 3]), ("[]", []), ("[5, -1, 5, 0]", [-1, 0, 5, 5])])
F("insertionSort", ["insertionSort", "sortInsertion"], "a", ["삽입 정렬로 배열을 오름차순 정렬한 새 배열을 반환하는"], ["sorts an array in ascending order using insertion sort"],
  ["const res = [...P1];\nfor (let i = 1; i < res.length; i++) {\n  const cur = res[i];\n  let j = i - 1;\n  while (j >= 0 && res[j] > cur) {\n    res[j + 1] = res[j];\n    j--;\n  }\n  res[j + 1] = cur;\n}\nreturn res;"],
  [("[3, 1, 2]", [1, 2, 3]), ("[]", []), ("[5, -1, 5, 0]", [-1, 0, 5, 5])], hold=True)
F("quickSort", ["quickSort", "quick", "sortQuick"], "a", ["퀵 정렬로 배열을 오름차순 정렬한 새 배열을 반환하는"], ["sorts an array in ascending order using quicksort"],
  ["if (P1.length <= 1) return P1;\nconst pivot = P1[0];\nconst left = P1.slice(1).filter((x) => x < pivot);\nconst right = P1.slice(1).filter((x) => x >= pivot);\nreturn [...NAME(left), pivot, ...NAME(right)];"],
  [("[3, 1, 2]", [1, 2, 3]), ("[]", []), ("[5, -1, 5, 0]", [-1, 0, 5, 5])])
F("mergeSort", ["mergeSort", "sortMerge", "msort"], "a", ["병합 정렬로 배열을 오름차순 정렬한 새 배열을 반환하는"], ["sorts an array in ascending order using merge sort"],
  ["if (P1.length <= 1) return P1;\nconst mid = Math.floor(P1.length / 2);\nconst left = NAME(P1.slice(0, mid));\nconst right = NAME(P1.slice(mid));\nconst res = [];\nlet i = 0;\nlet j = 0;\nwhile (i < left.length && j < right.length) {\n  if (left[i] <= right[j]) {\n    res.push(left[i++]);\n  } else {\n    res.push(right[j++]);\n  }\n}\nreturn res.concat(left.slice(i)).concat(right.slice(j));"],
  [("[3, 1, 2]", [1, 2, 3]), ("[]", []), ("[5, -1, 5, 0]", [-1, 0, 5, 5])])
F("binarySearch", ["binarySearch", "bsearch", "searchSorted"], "a x", ["정렬된 배열에서 이진 탐색으로 값의 인덱스를 찾는(없으면 -1)"], ["finds the index of a value in a sorted array using binary search, or -1"],
  ["let lo = 0;\nlet hi = P1.length - 1;\nwhile (lo <= hi) {\n  const mid = Math.floor((lo + hi) / 2);\n  if (P1[mid] === P2) return mid;\n  if (P1[mid] < P2) {\n    lo = mid + 1;\n  } else {\n    hi = mid - 1;\n  }\n}\nreturn -1;"],
  [("[1, 3, 5, 7, 9], 7", 3), ("[1, 3, 5], 4", -1), ("[], 1", -1)])
F("linearSearch", ["linearSearch", "findIndexOf", "indexOfValue"], "a x", ["배열을 앞에서부터 살펴 값의 인덱스를 찾는(없으면 -1)"], ["finds the index of a value by scanning the array, or -1"],
  ["for (let i = 0; i < P1.length; i++) {\n  if (P1[i] === P2) return i;\n}\nreturn -1;"],
  [("[4, 5, 6], 6", 2), ("[4, 5, 6], 1", -1), ("[], 1", -1)])

# ---------------------------------------------------------------- 숫자
F("factorial", ["factorial", "fact", "factorialOf"], "n", ["n의 팩토리얼을 계산하는"], ["computes the factorial of n"],
  ["let res = 1;\nfor (let i = 2; i <= P1; i++) {\n  res *= i;\n}\nreturn res;", "if (P1 <= 1) return 1;\nreturn P1 * NAME(P1 - 1);"],
  [("5", 120), ("0", 1), ("1", 1)])
F("fibonacci", ["fibonacci", "fib", "nthFibonacci"], "n", ["n번째 피보나치 수를 반환하는(0번째는 0, 1번째는 1)"], ["returns the nth Fibonacci number, where fib(0) = 0 and fib(1) = 1"],
  ["let a = 0;\nlet b = 1;\nfor (let i = 0; i < P1; i++) {\n  const tmp = a + b;\n  a = b;\n  b = tmp;\n}\nreturn a;"],
  [("0", 0), ("1", 1), ("10", 55)])
F("isPrime", ["isPrime", "checkPrime", "primeTest"], "n", ["소수인지 판별하는"], ["checks whether a number is prime"],
  ["if (P1 < 2) return false;\nfor (let i = 2; i * i <= P1; i++) {\n  if (P1 % i === 0) return false;\n}\nreturn true;"],
  [("7", True), ("1", False), ("9", False), ("2", True)])
F("gcd", ["gcd", "greatestCommonDivisor", "findGcd"], "n n2", ["두 수의 최대공약수를 구하는"], ["computes the greatest common divisor of two numbers"],
  ["let a = P1;\nlet b = P2;\nwhile (b !== 0) {\n  const tmp = a % b;\n  a = b;\n  b = tmp;\n}\nreturn a;", "if (P2 === 0) return P1;\nreturn NAME(P2, P1 % P2);"],
  [("12, 18", 6), ("7, 5", 1), ("10, 0", 10)])
F("lcm", ["lcm", "leastCommonMultiple"], "n n2", ["두 수의 최소공배수를 구하는"], ["computes the least common multiple of two numbers"],
  ["let a = P1;\nlet b = P2;\nwhile (b !== 0) {\n  const tmp = a % b;\n  a = b;\n  b = tmp;\n}\nreturn (P1 * P2) / a;"],
  [("4, 6", 12), ("3, 5", 15), ("7, 7", 7)], hold=True)
F("power", ["power", "pow", "raiseTo"], "n n2", ["밑을 지수만큼 거듭제곱한 값을 반복문으로 계산하는"], ["raises a base to a non-negative integer exponent using a loop"],
  ["let res = 1;\nfor (let i = 0; i < P2; i++) {\n  res *= P1;\n}\nreturn res;"],
  [("2, 10", 1024), ("5, 0", 1), ("3, 3", 27)])
F("isEven", ["isEven", "even", "checkEven"], "n", ["짝수인지 확인하는"], ["checks whether a number is even"],
  ["return P1 % 2 === 0;"], [("4", True), ("7", False), ("0", True)])
F("clamp", ["clamp", "limitRange", "clampValue"], "n n2 n3", ["값을 최솟값과 최댓값 사이로 제한하는"], ["clamps a value between a minimum and a maximum"],
  ["return Math.max(P2, Math.min(P3, P1));", "if (P1 < P2) return P2;\nif (P1 > P3) return P3;\nreturn P1;"],
  [("5, 0, 10", 5), ("-3, 0, 10", 0), ("42, 0, 10", 10)])
F("sumDigits", ["sumDigits", "digitSum", "addDigits"], "n", ["양의 정수의 각 자릿수를 더한 값을 반환하는"], ["returns the sum of the digits of a positive integer"],
  ["let res = 0;\nlet cur = P1;\nwhile (cur > 0) {\n  res += cur % 10;\n  cur = Math.floor(cur / 10);\n}\nreturn res;"],
  [("123", 6), ("0", 0), ("9999", 36)])
F("reverseNumber", ["reverseNumber", "reverseDigits"], "n", ["양의 정수의 자릿수 순서를 뒤집은 수를 반환하는"], ["reverses the digits of a positive integer"],
  ["let res = 0;\nlet cur = P1;\nwhile (cur > 0) {\n  res = res * 10 + (cur % 10);\n  cur = Math.floor(cur / 10);\n}\nreturn res;"],
  [("123", 321), ("100", 1), ("7", 7)], hold=True)
F("isPerfectSquare", ["isPerfectSquare", "isSquare", "checkSquare"], "n", ["완전제곱수인지 확인하는"], ["checks whether a number is a perfect square"],
  ["const r = Math.round(Math.sqrt(P1));\nreturn r * r === P1;"], [("16", True), ("15", False), ("0", True)])
F("primesUpTo", ["primesUpTo", "listPrimes", "sieve"], "n", ["n 이하의 모든 소수를 배열로 반환하는"], ["returns all prime numbers up to n"],
  ["const res = [];\nfor (let i = 2; i <= P1; i++) {\n  let ok = true;\n  for (let j = 2; j * j <= i; j++) {\n    if (i % j === 0) {\n      ok = false;\n      break;\n    }\n  }\n  if (ok) res.push(i);\n}\nreturn res;"],
  [("10", [2, 3, 5, 7]), ("1", []), ("2", [2])])
F("collatz", ["collatzSteps", "collatzLength"], "n", ["콜라츠 추측에 따라 1이 될 때까지 걸리는 단계 수를 세는(짝수면 2로 나누고 홀수면 3배 더하기 1)"],
  ["counts the Collatz steps needed to reach 1 (halve if even, otherwise triple and add one)"],
  ["let cnt = 0;\nlet cur = P1;\nwhile (cur !== 1) {\n  cur = cur % 2 === 0 ? cur / 2 : cur * 3 + 1;\n  cnt++;\n}\nreturn cnt;"],
  [("1", 0), ("6", 8), ("16", 4)], hold=True)
F("toBinary", ["toBinary", "decimalToBinary", "binaryString"], "n", ["음이 아닌 정수를 2진수 문자열로 바꾸는"], ["converts a non-negative integer to a binary string"],
  ["if (P1 === 0) return '0';\nlet res = '';\nlet cur = P1;\nwhile (cur > 0) {\n  res = (cur % 2) + res;\n  cur = Math.floor(cur / 2);\n}\nreturn res;"],
  [("5", "101"), ("0", "0"), ("8", "1000")])
F("countDigits", ["countDigits", "digitCount", "numberLength"], "n", ["음이 아닌 정수의 자릿수 개수를 세는"], ["counts the digits of a non-negative integer"],
  ["return String(P1).length;"], [("12345", 5), ("0", 1), ("99", 2)])
F("isLeapYear", ["isLeapYear", "leapYear", "checkLeapYear"], "n", ["윤년인지 확인하는"], ["checks whether a year is a leap year"],
  ["return (P1 % 4 === 0 && P1 % 100 !== 0) || P1 % 400 === 0;"], [("2024", True), ("1900", False), ("2000", True), ("2023", False)])
F("fizzBuzz", ["fizzBuzz", "fizzbuzz", "fizzBuzzList"], "n", ["1부터 n까지 3의 배수는 'Fizz', 5의 배수는 'Buzz', 둘 다면 'FizzBuzz', 나머지는 숫자를 담은 배열을 반환하는"],
  ["returns an array from 1 to n with 'Fizz' for multiples of 3, 'Buzz' for multiples of 5 and 'FizzBuzz' for both"],
  ["const res = [];\nfor (let i = 1; i <= P1; i++) {\n  if (i % 15 === 0) res.push('FizzBuzz');\n  else if (i % 3 === 0) res.push('Fizz');\n  else if (i % 5 === 0) res.push('Buzz');\n  else res.push(i);\n}\nreturn res;"],
  [("5", [1, 2, "Fizz", 4, "Buzz"]), ("0", []), ("15", [1, 2, "Fizz", 4, "Buzz", "Fizz", 7, 8, "Fizz", "Buzz", 11, "Fizz", 13, 14, "FizzBuzz"])])
F("c2f", ["celsiusToFahrenheit", "toFahrenheit", "cToF"], "n", ["섭씨 온도를 화씨로 바꾸는"], ["converts Celsius to Fahrenheit"],
  ["return (P1 * 9) / 5 + 32;"], [("0", 32), ("100", 212), ("-40", -40)])
F("sumTo", ["sumTo", "sumUpTo", "triangular"], "n", ["1부터 n까지의 합을 구하는"], ["returns the sum of the integers from 1 to n"],
  ["let res = 0;\nfor (let i = 1; i <= P1; i++) {\n  res += i;\n}\nreturn res;", "return (P1 * (P1 + 1)) / 2;"],
  [("10", 55), ("1", 1), ("0", 0)])
F("armstrong", ["isArmstrong", "isNarcissistic"], "n", ["각 자릿수를 자릿수 개수만큼 거듭제곱해 더한 값이 자기 자신과 같은지(암스트롱 수) 확인하는"],
  ["checks whether a number equals the sum of its digits each raised to the number of digits"],
  ["const d = String(P1).split('');\nlet acc = 0;\nfor (const ch of d) {\n  acc += Math.pow(Number(ch), d.length);\n}\nreturn acc === P1;"],
  [("153", True), ("10", False), ("9474", True)], hold=True)
F("degToRad", ["degToRad", "toRadians", "degreesToRadians"], "n", ["각도(도)를 라디안으로 바꾸는"], ["converts degrees to radians"],
  ["return (P1 * Math.PI) / 180;"], [("180", 3.141593), ("0", 0), ("90", 1.570796)])
F("lerp", ["lerp", "mix", "interpolate"], "n n2 n3", ["두 값 사이를 비율 t로 선형 보간하는"], ["linearly interpolates between two values by a ratio t"],
  ["return P1 + (P2 - P1) * P3;"], [("0, 10, 0.5", 5), ("2, 4, 0", 2), ("2, 4, 1", 4)])
F("roundTo", ["roundTo", "roundDecimals", "toDecimals"], "n n2", ["숫자를 소수점 아래 지정한 자릿수까지 반올림하는"], ["rounds a number to a given number of decimal places"],
  ["const p = Math.pow(10, P2);\nreturn Math.round(P1 * p) / p;"], [("3.14159, 2", 3.14), ("2.5, 0", 3), ("1.005, 1", 1)])

# ---------------------------------------------------------------- 문자열
F("reverseString", ["reverseString", "reverseText", "flipString"], "s", ["문자열을 뒤집어 반환하는"], ["reverses a string"],
  ["return P1.split('').reverse().join('');", "let res = '';\nfor (let i = P1.length - 1; i >= 0; i--) {\n  res += P1[i];\n}\nreturn res;"],
  [("'hello'", "olleh"), ("''", ""), ("'ab'", "ba")])
F("isPalindrome", ["isPalindrome", "palindrome", "checkPalindrome"], "s", ["문자열이 회문(앞뒤가 같은 글)인지 확인하는"], ["checks whether a string is a palindrome"],
  ["let lo = 0;\nlet hi = P1.length - 1;\nwhile (lo < hi) {\n  if (P1[lo] !== P1[hi]) return false;\n  lo++;\n  hi--;\n}\nreturn true;", "return P1 === P1.split('').reverse().join('');"],
  [("'level'", True), ("'hello'", False), ("''", True)])
F("countVowels", ["countVowels", "vowelCount"], "s", ["문자열에 들어 있는 영어 모음(a, e, i, o, u)의 개수를 세는"], ["counts the vowels (a, e, i, o, u) in a string"],
  ["let cnt = 0;\nfor (const ch of P1.toLowerCase()) {\n  if ('aeiou'.includes(ch)) cnt++;\n}\nreturn cnt;"],
  [("'hello'", 2), ("'xyz'", 0), ("'AEIOU'", 5)], hold=True)
F("capitalize", ["capitalize", "upperFirst", "capitalizeFirst"], "s", ["문자열의 첫 글자만 대문자로 바꾸는"], ["capitalizes the first letter of a string"],
  ["if (P1.length === 0) return '';\nreturn P1[0].toUpperCase() + P1.slice(1);"], [("'hello'", "Hello"), ("''", ""), ("'a'", "A")])
F("titleCase", ["titleCase", "toTitleCase", "capitalizeWords"], "s", ["각 단어의 첫 글자를 대문자로 바꾸는"], ["capitalizes the first letter of every word"],
  ["return P1.split(' ').map((w) => (w ? w[0].toUpperCase() + w.slice(1) : w)).join(' ');"],
  [("'hello big world'", "Hello Big World"), ("''", ""), ("'a'", "A")])
F("camelToSnake", ["camelToSnake", "toSnakeCase", "snakeCase"], "s", ["camelCase 문자열을 snake_case로 바꾸는"], ["converts a camelCase string to snake_case"],
  ["return P1.replace(/[A-Z]/g, (ch) => '_' + ch.toLowerCase());"], [("'helloWorld'", "hello_world"), ("'abc'", "abc"), ("'myVarName'", "my_var_name")])
F("snakeToCamel", ["snakeToCamel", "toCamelCase"], "s", ["snake_case 문자열을 camelCase로 바꾸는"], ["converts a snake_case string to camelCase"],
  ["return P1.replace(/_([a-z])/g, (all, ch) => ch.toUpperCase());"], [("'hello_world'", "helloWorld"), ("'abc'", "abc"), ("'my_var_name'", "myVarName")], hold=True)
F("countWords", ["countWords", "wordCount", "numberOfWords"], "s", ["문자열의 단어 수를 세는"], ["counts the words in a string"],
  ["const t = P1.trim();\nif (t === '') return 0;\nreturn t.split(/\\s+/).length;"], [("'hello big world'", 3), ("''", 0), ("'  one  '", 1)])
F("longestWord", ["longestWord", "findLongestWord", "longest"], "s", ["문장에서 가장 긴 단어를 반환하는"], ["returns the longest word in a sentence"],
  ["let best = '';\nfor (const w of P1.split(' ')) {\n  if (w.length > best.length) best = w;\n}\nreturn best;"],
  [("'a quick brown fox'", "quick"), ("'hi'", "hi"), ("''", "")])
F("repeatString", ["repeatString", "repeatText", "times"], "s n2", ["문자열을 n번 반복해 이어 붙이는"], ["repeats a string n times"],
  ["let res = '';\nfor (let i = 0; i < P2; i++) {\n  res += P1;\n}\nreturn res;", "return P1.repeat(P2);"],
  [("'ab', 3", "ababab"), ("'x', 0", ""), ("'', 4", "")])
F("truncate", ["truncate", "shorten", "ellipsis"], "s n2", ["문자열이 최대 길이보다 길면 잘라내고 끝에 '...'을 붙이는"], ["cuts a string to a maximum length and appends '...' when it is too long"],
  ["if (P1.length <= P2) return P1;\nreturn P1.slice(0, P2) + '...';"], [("'hello world', 5", "hello..."), ("'hi', 5", "hi"), ("'abc', 3", "abc")])
F("isAnagram", ["isAnagram", "areAnagrams", "anagram"], "s s2", ["두 문자열이 같은 글자들로 이루어졌는지(애너그램) 확인하는"], ["checks whether two strings are anagrams of each other"],
  ["const norm = (w) => w.toLowerCase().split('').sort().join('');\nreturn norm(P1) === norm(P2);"],
  [("'listen', 'silent'", True), ("'abc', 'abd'", False), ("'', ''", True)])
F("charFrequency", ["charFrequency", "countChars", "letterCount"], "s", ["각 글자가 몇 번 나오는지 객체로 반환하는"], ["returns an object counting how often each character appears"],
  ["const freq = {};\nfor (const ch of P1) {\n  freq[ch] = (freq[ch] || 0) + 1;\n}\nreturn freq;"],
  [("'aab'", {"a": 2, "b": 1}), ("''", {}), ("'xyx'", {"x": 2, "y": 1})])
F("removeSpaces", ["removeSpaces", "stripSpaces", "noSpaces"], "s", ["문자열에서 모든 공백을 제거하는"], ["removes all whitespace from a string"],
  ["return P1.replace(/\\s/g, '');"], [("'a b  c'", "abc"), ("''", ""), ("' x '", "x")])
F("countChar", ["countChar", "charCount", "occurrencesOf"], "s s2", ["문자열에서 특정 글자가 몇 번 나오는지 세는"], ["counts how many times a character appears in a string"],
  ["let cnt = 0;\nfor (const ch of P1) {\n  if (ch === P2) cnt++;\n}\nreturn cnt;"], [("'banana', 'a'", 3), ("'', 'a'", 0), ("'abc', 'z'", 0)])
F("firstUnique", ["firstUniqueChar", "firstNonRepeating"], "s", ["문자열에서 한 번만 나오는 첫 번째 글자를 반환하는(없으면 null)"], ["returns the first character that appears only once, or null"],
  ["for (const ch of P1) {\n  if (P1.indexOf(ch) === P1.lastIndexOf(ch)) return ch;\n}\nreturn null;"], [("'aabcc'", "b"), ("'aabb'", None), ("'xyz'", "x")], hold=True)
F("toKebab", ["toKebabCase", "kebabCase", "slugify"], "s", ["공백으로 구분된 문장을 소문자 kebab-case로 바꾸는"], ["converts a space-separated phrase to lowercase kebab-case"],
  ["return P1.trim().toLowerCase().split(/\\s+/).join('-');"], [("'Hello Big World'", "hello-big-world"), ("'one'", "one"), ("' a  b '", "a-b")])
F("padLeft", ["padLeft", "leftPad", "padStart"], "s n2 s2", ["문자열이 지정한 길이가 될 때까지 왼쪽에 채움 문자를 붙이는"], ["pads a string on the left with a character until it reaches a given length"],
  ["let res = P1;\nwhile (res.length < P2) {\n  res = P3 + res;\n}\nreturn res;"], [("'7', 3, '0'", "007"), ("'abc', 2, '-'", "abc"), ("'', 2, 'x'", "xx")])
F("reverseWords", ["reverseWords", "flipWords"], "s", ["문장의 단어 순서를 뒤집는"], ["reverses the order of the words in a sentence"],
  ["return P1.split(' ').reverse().join(' ');"], [("'a b c'", "c b a"), ("'hello'", "hello"), ("'one two'", "two one")], hold=True)
F("hexToRgb", ["hexToRgb", "parseHexColor", "hexColorToRgb"], "s", ["'#rrggbb' 색상 문자열을 [r, g, b] 배열로 바꾸는"], ["converts a '#rrggbb' color string to an [r, g, b] array"],
  ["return [parseInt(P1.slice(1, 3), 16), parseInt(P1.slice(3, 5), 16), parseInt(P1.slice(5, 7), 16)];"],
  [("'#ff0000'", [255, 0, 0]), ("'#000000'", [0, 0, 0]), ("'#3498db'", [52, 152, 219])])
F("rgbToHex", ["rgbToHex", "toHexColor", "rgbToHexString"], "n n2 n3", ["r, g, b 값을 '#rrggbb' 문자열로 바꾸는"], ["converts r, g, b values to a '#rrggbb' string"],
  ["const h = (v) => v.toString(16).padStart(2, '0');\nreturn '#' + h(P1) + h(P2) + h(P3);"], [("255, 0, 0", "#ff0000"), ("0, 0, 0", "#000000"), ("52, 152, 219", "#3498db")])
F("formatTime", ["formatTime", "secondsToClock", "toMinutesSeconds"], "n", ["초를 'mm:ss' 형식 문자열로 바꾸는"], ["formats a number of seconds as 'mm:ss'"],
  ["const mm = String(Math.floor(P1 / 60)).padStart(2, '0');\nconst ss = String(P1 % 60).padStart(2, '0');\nreturn mm + ':' + ss;"], [("75", "01:15"), ("0", "00:00"), ("600", "10:00")])

# ---------------------------------------------------------------- 객체·자료구조·고차 함수
F("stack", ["Stack", "ArrayStack", "SimpleStack"], "", ["push, pop, peek, size, isEmpty 메서드를 가진 스택 클래스"], ["a stack class with push, pop, peek, size and isEmpty methods"],
  ["class NAME {\n  constructor() {\n    this.elements = [];\n  }\n\n  push(x) {\n    this.elements.push(x);\n  }\n\n  pop() {\n    return this.elements.pop();\n  }\n\n  peek() {\n    return this.elements[this.elements.length - 1];\n  }\n\n  size() {\n    return this.elements.length;\n  }\n\n  isEmpty() {\n    return this.elements.length === 0;\n  }\n}"],
  [("(() => { const s = new NAME(); s.push(1); s.push(2); return [s.pop(), s.peek(), s.size(), s.isEmpty()]; })()", [2, 1, 1, False]),
   ("new NAME().isEmpty()", True)], raw=True)
F("queue", ["Queue", "ArrayQueue", "SimpleQueue"], "", ["enqueue, dequeue, front, size, isEmpty 메서드를 가진 큐 클래스"], ["a queue class with enqueue, dequeue, front, size and isEmpty methods"],
  ["class NAME {\n  constructor() {\n    this.elements = [];\n  }\n\n  enqueue(x) {\n    this.elements.push(x);\n  }\n\n  dequeue() {\n    return this.elements.shift();\n  }\n\n  front() {\n    return this.elements[0];\n  }\n\n  size() {\n    return this.elements.length;\n  }\n\n  isEmpty() {\n    return this.elements.length === 0;\n  }\n}"],
  [("(() => { const q = new NAME(); q.enqueue(1); q.enqueue(2); return [q.dequeue(), q.front(), q.size(), q.isEmpty()]; })()", [1, 2, 1, False]),
   ("new NAME().isEmpty()", True)], raw=True)
F("emitter", ["EventEmitter", "Emitter", "EventBus"], "", ["on(이벤트, 함수)으로 등록하고 emit(이벤트, 값)으로 호출하는 이벤트 에미터 클래스"], ["an event emitter class with on(event, handler) and emit(event, value)"],
  ["class NAME {\n  constructor() {\n    this.handlers = {};\n  }\n\n  on(event, handler) {\n    if (!this.handlers[event]) this.handlers[event] = [];\n    this.handlers[event].push(handler);\n  }\n\n  emit(event, payload) {\n    for (const h of this.handlers[event] || []) {\n      h(payload);\n    }\n  }\n}"],
  [("(() => { const e = new NAME(); const got = []; e.on('a', (v) => got.push(v)); e.on('a', (v) => got.push(v * 2)); e.emit('a', 3); e.emit('b', 1); return got; })()", [3, 6])], raw=True)
F("groupBy", ["groupBy", "groupByKey", "bucketBy"], "a k", ["객체 배열을 특정 키의 값으로 묶어 객체로 반환하는"], ["groups an array of objects by the value of a key"],
  ["const res = {};\nfor (const x of P1) {\n  const g = x[P2];\n  if (!res[g]) res[g] = [];\n  res[g].push(x);\n}\nreturn res;"],
  [("[{ t: 'a', v: 1 }, { t: 'b', v: 2 }, { t: 'a', v: 3 }], 't'", {"a": [{"t": "a", "v": 1}, {"t": "a", "v": 3}], "b": [{"t": "b", "v": 2}]}), ("[], 't'", {})])
F("pick", ["pick", "pickKeys", "selectKeys"], "o a2", ["객체에서 지정한 키들만 골라 새 객체로 반환하는"], ["returns a new object with only the given keys"],
  ["const res = {};\nfor (const k of P2) {\n  if (k in P1) res[k] = P1[k];\n}\nreturn res;"],
  [("{ a: 1, b: 2, c: 3 }, ['a', 'c']", {"a": 1, "c": 3}), ("{ a: 1 }, ['z']", {}), ("{}, []", {})])
F("invert", ["invert", "swapKeysValues"], "o", ["객체의 키와 값을 서로 바꾼 새 객체를 반환하는"], ["returns a new object with keys and values swapped"],
  ["const res = {};\nfor (const k of Object.keys(P1)) {\n  res[P1[k]] = k;\n}\nreturn res;"], [("{ a: 'x', b: 'y' }", {"x": "a", "y": "b"}), ("{}", {})], hold=True)
F("deepClone", ["deepClone", "cloneDeep", "deepCopy"], "o", ["중첩된 객체와 배열을 깊은 복사하는"], ["deep clones nested objects and arrays"],
  ["if (P1 === null || typeof P1 !== 'object') return P1;\nif (Array.isArray(P1)) return P1.map((x) => NAME(x));\nconst res = {};\nfor (const k of Object.keys(P1)) {\n  res[k] = NAME(P1[k]);\n}\nreturn res;"],
  [("(() => { const a = { x: [1, { y: 2 }] }; const b = NAME(a); b.x[1].y = 9; return [a.x[1].y, b.x[1].y]; })()", [2, 9]), ("NAME(5)", 5)], raw=False)
F("memoize", ["memoize", "memo", "cached"], "f", ["같은 인자로 다시 호출하면 저장해 둔 결과를 돌려주는 메모이제이션"], ["memoizes a single-argument function so repeated calls reuse the cached result"],
  ["const cache = {};\nreturn (x) => {\n  if (!(x in cache)) cache[x] = P1(x);\n  return cache[x];\n};"],
  [("(() => { let calls = 0; const f = NAME((x) => { calls++; return x * 2; }); return [f(2), f(2), f(3), calls]; })()", [4, 4, 6, 2])])
F("sortByKey", ["sortByKey", "sortBy", "orderBy"], "a k", ["객체 배열을 특정 키의 값 기준 오름차순으로 정렬한 새 배열을 반환하는"], ["returns a new array of objects sorted ascending by a key"],
  ["return [...P1].sort((a, b) => (a[P2] > b[P2] ? 1 : a[P2] < b[P2] ? -1 : 0));"],
  [("[{ v: 3 }, { v: 1 }, { v: 2 }], 'v'", [{"v": 1}, {"v": 2}, {"v": 3}]), ("[], 'v'", [])])
F("debounce", ["debounce", "debounced", "makeDebounce"], "f n2", ["마지막 호출 후 지정한 시간(ms)이 지나야 함수가 실행되는 디바운스"], ["debounces a function so it runs only after a delay in ms since the last call"],
  ["let timer = null;\nreturn (...args) => {\n  clearTimeout(timer);\n  timer = setTimeout(() => P1(...args), P2);\n};"], [])
F("throttle", ["throttle", "throttled", "makeThrottle"], "f n2", ["지정한 시간(ms) 동안 한 번만 실행되게 하는 스로틀"], ["throttles a function so it runs at most once per interval in ms"],
  ["let lastTime = 0;\nreturn (...args) => {\n  const now = Date.now();\n  if (now - lastTime >= P2) {\n    lastTime = now;\n    P1(...args);\n  }\n};"], [])
F("sleep", ["sleep", "wait", "delay"], "n", ["지정한 밀리초 뒤에 완료되는 Promise를 반환하는"], ["returns a Promise that resolves after a number of milliseconds"],
  ["return new Promise((resolve) => setTimeout(resolve, P1));"], [])

# ---------------------------------------------------------------- 벡터·행렬·충돌
F("transpose", ["transpose", "transposeMatrix", "flipMatrix"], "m", ["2차원 배열(행렬)의 행과 열을 바꾼 전치 행렬을 반환하는"], ["returns the transpose of a matrix"],
  ["const res = [];\nfor (let c = 0; c < P1[0].length; c++) {\n  const row = [];\n  for (let r = 0; r < P1.length; r++) {\n    row.push(P1[r][c]);\n  }\n  res.push(row);\n}\nreturn res;"],
  [("[[1, 2, 3], [4, 5, 6]]", [[1, 4], [2, 5], [3, 6]]), ("[[1]]", [[1]])])
F("matMul", ["matrixMultiply", "multiplyMatrices", "matMul"], "m a2", ["두 행렬의 곱을 계산하는"], ["multiplies two matrices"],
  ["const res = [];\nfor (let i = 0; i < P1.length; i++) {\n  const row = [];\n  for (let j = 0; j < P2[0].length; j++) {\n    let acc = 0;\n    for (let k = 0; k < P2.length; k++) {\n      acc += P1[i][k] * P2[k][j];\n    }\n    row.push(acc);\n  }\n  res.push(row);\n}\nreturn res;"],
  [("[[1, 2], [3, 4]], [[5, 6], [7, 8]]", [[19, 22], [43, 50]]), ("[[2]], [[3]]", [[6]]), ("[[1, 0], [0, 1]], [[4, 5], [6, 7]]", [[4, 5], [6, 7]])])
F("identity", ["identityMatrix", "identity", "eye"], "n", ["n x n 단위 행렬을 만드는"], ["creates an n by n identity matrix"],
  ["const res = [];\nfor (let i = 0; i < P1; i++) {\n  const row = [];\n  for (let j = 0; j < P1; j++) {\n    row.push(i === j ? 1 : 0);\n  }\n  res.push(row);\n}\nreturn res;"],
  [("2", [[1, 0], [0, 1]]), ("1", [[1]]), ("3", [[1, 0, 0], [0, 1, 0], [0, 0, 1]])])
F("vecAdd", ["vecAdd", "addVectors", "vectorAdd"], "a a2", ["같은 길이의 두 벡터(배열)를 원소별로 더하는"], ["adds two vectors of the same length element by element"],
  ["return P1.map((x, i) => x + P2[i]);"], [("[1, 2, 3], [4, 5, 6]", [5, 7, 9]), ("[0], [0]", [0]), ("[1, -1], [-1, 1]", [0, 0])])
F("dot", ["dot", "dotProduct", "innerProduct"], "a a2", ["두 벡터의 내적을 계산하는"], ["computes the dot product of two vectors"],
  ["let acc = 0;\nfor (let i = 0; i < P1.length; i++) {\n  acc += P1[i] * P2[i];\n}\nreturn acc;"], [("[1, 2, 3], [4, 5, 6]", 32), ("[1, 0], [0, 1]", 0), ("[2], [3]", 6)])
F("cross", ["cross", "crossProduct", "vecCross"], "a a2", ["두 3차원 벡터의 외적을 계산하는"], ["computes the cross product of two 3D vectors"],
  ["return [\n  P1[1] * P2[2] - P1[2] * P2[1],\n  P1[2] * P2[0] - P1[0] * P2[2],\n  P1[0] * P2[1] - P1[1] * P2[0]\n];"],
  [("[1, 0, 0], [0, 1, 0]", [0, 0, 1]), ("[1, 2, 3], [4, 5, 6]", [-3, 6, -3]), ("[1, 1, 1], [1, 1, 1]", [0, 0, 0])])
F("vecLength", ["vecLength", "magnitude", "vectorLength"], "a", ["벡터의 길이(크기)를 계산하는"], ["computes the length of a vector"],
  ["let acc = 0;\nfor (const x of P1) {\n  acc += x * x;\n}\nreturn Math.sqrt(acc);"], [("[3, 4]", 5), ("[0, 0, 0]", 0), ("[1, 2, 2]", 3)])
F("normalize", ["normalize", "unitVector", "toUnit"], "a", ["벡터를 길이가 1인 단위 벡터로 만드는(영벡터는 그대로)"], ["normalizes a vector to length 1, leaving the zero vector unchanged"],
  ["const len = Math.sqrt(P1.reduce((acc, x) => acc + x * x, 0));\nif (len === 0) return P1;\nreturn P1.map((x) => x / len);"], [("[3, 4]", [0.6, 0.8]), ("[0, 0]", [0, 0]), ("[0, 5, 0]", [0, 1, 0])])
F("distance", ["distance", "dist", "distanceBetween"], "n n2 n3 x", ["두 점 (x1, y1)과 (x2, y2) 사이의 거리를 계산하는"], ["computes the distance between the points (x1, y1) and (x2, y2)"],
  ["const dx = P3 - P1;\nconst dy = P4 - P2;\nreturn Math.sqrt(dx * dx + dy * dy);"], [("0, 0, 3, 4", 5), ("1, 1, 1, 1", 0), ("-1, 0, 2, 4", 5)])
F("aabb", ["rectsOverlap", "aabbCollide", "isColliding"], "o a2", ["x, y, w, h를 가진 두 사각형이 겹치는지(AABB 충돌) 확인하는"], ["checks whether two rectangles with x, y, w, h overlap (AABB collision)"],
  ["return P1.x < P2.x + P2.w && P1.x + P1.w > P2.x && P1.y < P2.y + P2.h && P1.y + P1.h > P2.y;"],
  [("{ x: 0, y: 0, w: 10, h: 10 }, { x: 5, y: 5, w: 10, h: 10 }", True), ("{ x: 0, y: 0, w: 10, h: 10 }, { x: 20, y: 0, w: 5, h: 5 }", False), ("{ x: 0, y: 0, w: 10, h: 10 }, { x: 10, y: 0, w: 5, h: 5 }", False)])
F("circleHit", ["circlesOverlap", "circleCollide"], "o a2", ["x, y, r을 가진 두 원이 겹치는지 확인하는"], ["checks whether two circles with x, y, r overlap"],
  ["const dx = P1.x - P2.x;\nconst dy = P1.y - P2.y;\nreturn Math.sqrt(dx * dx + dy * dy) < P1.r + P2.r;"],
  [("{ x: 0, y: 0, r: 5 }, { x: 6, y: 0, r: 2 }", True), ("{ x: 0, y: 0, r: 1 }, { x: 5, y: 0, r: 1 }", False)], hold=True)
F("rotatePoint", ["rotatePoint", "rotate2D", "rotateVector"], "n n2 n3", ["점 (x, y)를 원점 기준으로 주어진 각도(라디안)만큼 회전시킨 [x, y]를 반환하는"], ["rotates the point (x, y) around the origin by an angle in radians and returns [x, y]"],
  ["const c = Math.cos(P3);\nconst s = Math.sin(P3);\nreturn [P1 * c - P2 * s, P1 * s + P2 * c];"], [("1, 0, Math.PI / 2", [0, 1]), ("2, 3, 0", [2, 3]), ("0, 1, Math.PI", [0, -1])])

# ---------------------------------------------------------------- 그래프·동적 계획법·스택 활용
F("bfs", ["bfs", "breadthFirst", "bfsOrder"], "o x", ["인접 리스트 그래프를 너비 우선 탐색해 방문 순서를 배열로 반환하는"], ["runs breadth-first search on an adjacency list graph and returns the visit order"],
  ["const visited = [P2];\nconst queue = [P2];\nwhile (queue.length > 0) {\n  const node = queue.shift();\n  for (const next of P1[node] || []) {\n    if (!visited.includes(next)) {\n      visited.push(next);\n      queue.push(next);\n    }\n  }\n}\nreturn visited;"],
  [("{ a: ['b', 'c'], b: ['d'], c: ['d'], d: [] }, 'a'", ["a", "b", "c", "d"]), ("{ x: [] }, 'x'", ["x"])])
F("dfs", ["dfs", "depthFirst"], "o x", ["인접 리스트 그래프를 깊이 우선 탐색해 방문 순서를 배열로 반환하는"], ["runs depth-first search on an adjacency list graph and returns the visit order"],
  ["const visited = [];\nconst visit = (node) => {\n  if (visited.includes(node)) return;\n  visited.push(node);\n  for (const next of P1[node] || []) {\n    visit(next);\n  }\n};\nvisit(P2);\nreturn visited;"],
  [("{ a: ['b', 'c'], b: ['d'], c: ['d'], d: [] }, 'a'", ["a", "b", "d", "c"]), ("{ x: [] }, 'x'", ["x"])], hold=True)
F("climbStairs", ["climbStairs", "countWays", "stairWays"], "n", ["한 번에 1칸 또는 2칸씩 오를 때 n칸 계단을 오르는 방법의 수를 구하는"], ["counts the ways to climb n stairs taking 1 or 2 steps at a time"],
  ["let a = 1;\nlet b = 1;\nfor (let i = 2; i <= P1; i++) {\n  const tmp = a + b;\n  a = b;\n  b = tmp;\n}\nreturn b;"], [("1", 1), ("2", 2), ("5", 8)])
F("maxSubarray", ["maxSubarray", "maxSubarraySum", "kadane"], "a", ["연속된 부분 배열의 합 중 최댓값을 구하는(카데인 알고리즘)"], ["finds the maximum sum of a contiguous subarray (Kadane's algorithm)"],
  ["let best = P1[0];\nlet cur = P1[0];\nfor (let i = 1; i < P1.length; i++) {\n  cur = Math.max(P1[i], cur + P1[i]);\n  best = Math.max(best, cur);\n}\nreturn best;"],
  [("[-2, 1, -3, 4, -1, 2, 1, -5, 4]", 6), ("[1]", 1), ("[-3, -1, -2]", -1)])
F("balanced", ["isBalanced", "validBrackets", "checkBrackets"], "s", ["괄호 (), [], {}의 짝이 올바른지 스택으로 확인하는"], ["checks with a stack whether the brackets (), [] and {} are balanced"],
  ["const stack = [];\nconst pairs = { ')': '(', ']': '[', '}': '{' };\nfor (const ch of P1) {\n  if (ch === '(' || ch === '[' || ch === '{') {\n    stack.push(ch);\n  } else if (pairs[ch]) {\n    if (stack.pop() !== pairs[ch]) return false;\n  }\n}\nreturn stack.length === 0;"],
  [("'([]{})'", True), ("'(]'", False), ("'(('", False), ("''", True)])
F("coinChange", ["coinChange", "minCoins"], "a x", ["주어진 동전들로 목표 금액을 만드는 최소 동전 개수를 구하는(불가능하면 -1)"], ["finds the fewest coins needed to make an amount, or -1 if impossible"],
  ["const dp = new Array(P2 + 1).fill(Infinity);\ndp[0] = 0;\nfor (let i = 1; i <= P2; i++) {\n  for (const c of P1) {\n    if (c <= i && dp[i - c] + 1 < dp[i]) dp[i] = dp[i - c] + 1;\n  }\n}\nreturn dp[P2] === Infinity ? -1 : dp[P2];"],
  [("[1, 2, 5], 11", 3), ("[2], 3", -1), ("[1], 0", 0)], hold=True)
