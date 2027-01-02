/**
 * 267-A node 하네스용 확장자 생략 리졸버 — Next.js 의 확장자 없는 상대 import
 * (`./riot-lol`)를 Node 22 --experimental-strip-types 에서도 찾게 한다.
 */
export async function resolve(specifier, context, nextResolve) {
  try {
    return await nextResolve(specifier, context);
  } catch (err) {
    if (err && err.code === "ERR_MODULE_NOT_FOUND" && specifier.startsWith(".") && !specifier.endsWith(".ts")) {
      return nextResolve(`${specifier}.ts`, context);
    }
    throw err;
  }
}
